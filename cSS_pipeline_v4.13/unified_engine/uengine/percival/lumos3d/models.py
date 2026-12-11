"""lumos3d/models.py - Part B2: Data-efficient 3-D CNN (two heads), 2.5-D baseline, masked pretraining, and ensemble.

Designed for small sample sizes (~130-200 labelled candidates):
- Anisotropic 3-D convolutions: (3, 3, 1) in-surface followed by (1, 1, 3) along pial normal n
- 50k-200k parameters, GroupNorm, Dropout, AdamW weight decay
- Two heads: (1) candidate cSS classification logit, (2) 3-D ribbon extent segmentation (trained where reader masks exist)
- Self-supervised masked-patch reconstruction pretraining (training patients only, no labels)
- Augmentations: 90-deg normal rotations, u/v flips, intensity/contrast jitter, Gaussian noise, thick-slice simulation
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


def select_device(prefer="auto", num_threads=2):
    """Select torch device ('mps' or 'cpu') and set CPU thread cap for polite Mac sharing."""
    torch.set_num_threads(int(num_threads))
    if prefer == "cpu":
        return torch.device("cpu")
    if prefer in ("auto", "mps") and hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def _gn(ch):
    g = min(8, ch)
    while ch % g != 0 and g > 1:
        g -= 1
    return nn.GroupNorm(g, ch)


class AnisoSepBlock3D(nn.Module):
    """Anisotropic separable 3-D block: (3,3,1) surface conv then (1,1,3) depth conv."""

    def __init__(self, in_ch, out_ch, stride_uv=1, dropout=0.1):
        super().__init__()
        self.conv_uv = nn.Conv3d(in_ch, out_ch, kernel_size=(3, 3, 1), stride=(stride_uv, stride_uv, 1), padding=(1, 1, 0), bias=False)
        self.gn1 = _gn(out_ch)
        self.conv_n = nn.Conv3d(out_ch, out_ch, kernel_size=(1, 1, 3), stride=1, padding=(0, 0, 1), bias=False)
        self.gn2 = _gn(out_ch)
        self.drop = nn.Dropout3d(dropout) if dropout > 0 else nn.Identity()
        self.skip = (
            nn.Sequential(nn.Conv3d(in_ch, out_ch, kernel_size=1, stride=(stride_uv, stride_uv, 1), bias=False), _gn(out_ch))
            if (in_ch != out_ch or stride_uv != 1)
            else nn.Identity()
        )

    def forward(self, x):
        h = F.silu(self.gn1(self.conv_uv(x)))
        h = self.drop(h)
        h = self.gn2(self.conv_n(h))
        return F.silu(h + self.skip(x))


class Lumos3DRibbonNet(nn.Module):
    """Two-head 3-D CNN on cortical ribbon volumes (B, C, 64, 64, 11) + optional context vector."""

    def __init__(self, in_channels=11, context_dim=0, base_ch=20, dropout=0.25):
        super().__init__()
        c1, c2, c3, c4 = base_ch, base_ch * 2, base_ch * 3, base_ch * 3  # 20, 40, 60, 60 (~95k params)
        self.enc1 = AnisoSepBlock3D(in_channels, c1, stride_uv=1, dropout=0.05)   # 64x64x11
        self.enc2 = AnisoSepBlock3D(c1, c2, stride_uv=2, dropout=0.10)            # 32x32x11
        self.enc3 = AnisoSepBlock3D(c2, c3, stride_uv=2, dropout=0.10)            # 16x16x11
        self.enc4 = AnisoSepBlock3D(c3, c4, stride_uv=2, dropout=0.15)            # 8x8x11

        feat_dim = c4 * 2 + context_dim
        self.ctx_dim = context_dim
        self.cls_head = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(feat_dim, 32),
            nn.SiLU(),
            nn.Dropout(dropout * 0.5),
            nn.Linear(32, 1),
        )
        # Lightweight segmentation decoder head (predicts lesion extent in ribbon + masked reconstruction)
        self.seg_dec = nn.Sequential(
            nn.ConvTranspose3d(c4, c2, kernel_size=(4, 4, 1), stride=(4, 4, 1), bias=False),  # 32x32x11
            _gn(c2),
            nn.SiLU(),
            nn.ConvTranspose3d(c2, c1, kernel_size=(2, 2, 1), stride=(2, 2, 1), bias=False),  # 64x64x11
            _gn(c1),
            nn.SiLU(),
            nn.Conv3d(c1, 1, kernel_size=1),
        )
        self.recon_head = nn.Conv3d(c1, 1, kernel_size=1)

    def encode(self, x):
        h1 = self.enc1(x)
        h2 = self.enc2(h1)
        h3 = self.enc3(h2)
        h4 = self.enc4(h3)
        return h4

    def forward(self, x, ctx=None, return_seg=False):
        h4 = self.encode(x)
        avg_p = h4.mean(dim=(2, 3, 4))
        max_p = h4.amax(dim=(2, 3, 4))
        feat = torch.cat([avg_p, max_p], dim=1)
        if self.ctx_dim > 0:
            if ctx is None:
                ctx = torch.zeros(x.shape[0], self.ctx_dim, device=x.device, dtype=x.dtype)
            feat = torch.cat([feat, ctx], dim=1)
        logit = self.cls_head(feat).squeeze(-1)
        if return_seg:
            seg_logit = self.seg_dec(h4).squeeze(1)
            return logit, seg_logit
        return logit

    def reconstruct(self, x):
        """Self-supervised reconstruction head for masked-patch pretraining."""
        h4 = self.encode(x)
        # Reuse seg_dec's spatial upsampling except final 1x1 conv
        u1 = self.seg_dec[2](self.seg_dec[1](self.seg_dec[0](h4)))
        u2 = self.seg_dec[5](self.seg_dec[4](self.seg_dec[3](u1)))
        return self.recon_head(u2).squeeze(1)


class Lumos3DCubeNet(nn.Module):
    """Dual-input 3-D CNN combining cortical ribbon (B, C_r, 64, 64, 11) and native 3-D cube (B, C_c, 40, 40, 40)."""

    def __init__(self, ribbon_ch=11, cube_ch=13, context_dim=0, base_ch=16, dropout=0.25):
        super().__init__()
        self.ribbon_net = Lumos3DRibbonNet(in_channels=ribbon_ch, context_dim=0, base_ch=base_ch, dropout=dropout)
        c1, c2, c3 = base_ch, base_ch * 2, base_ch * 2
        self.cube_enc = nn.Sequential(
            nn.Conv3d(cube_ch, c1, kernel_size=3, stride=2, padding=1, bias=False),  # 20^3
            _gn(c1), nn.SiLU(),
            nn.Conv3d(c1, c2, kernel_size=3, stride=2, padding=1, bias=False),       # 10^3
            _gn(c2), nn.SiLU(),
            nn.Conv3d(c2, c3, kernel_size=3, stride=2, padding=1, bias=False),       # 5^3
            _gn(c3), nn.SiLU(),
        )
        r_dim = (base_ch * 3) * 2
        c_dim = c3 * 2
        self.ctx_dim = context_dim
        self.head = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(r_dim + c_dim + context_dim, 32),
            nn.SiLU(),
            nn.Dropout(dropout * 0.5),
            nn.Linear(32, 1),
        )

    def forward(self, ribbon, cube, ctx=None, return_seg=False):
        h4 = self.ribbon_net.encode(ribbon)
        rf = torch.cat([h4.mean(dim=(2, 3, 4)), h4.amax(dim=(2, 3, 4))], dim=1)
        hc = self.cube_enc(cube)
        cf = torch.cat([hc.mean(dim=(2, 3, 4)), hc.amax(dim=(2, 3, 4))], dim=1)
        parts = [rf, cf]
        if self.ctx_dim > 0:
            if ctx is None:
                ctx = torch.zeros(ribbon.shape[0], self.ctx_dim, device=ribbon.device, dtype=ribbon.dtype)
            parts.append(ctx)
        logit = self.head(torch.cat(parts, dim=1)).squeeze(-1)
        if return_seg:
            seg_logit = self.ribbon_net.seg_dec(h4).squeeze(1)
            return logit, seg_logit
        return logit


class Lumos25DRibbonNet(nn.Module):
    """2.5-D baseline: flattens depth N into channels (B, C*N, 64, 64) and applies 2-D convolutions."""

    def __init__(self, in_channels=11, n_steps=11, context_dim=0, base_ch=24, dropout=0.25):
        super().__init__()
        self.ctx_dim = context_dim
        c_in = in_channels * n_steps
        self.enc = nn.Sequential(
            nn.Conv2d(c_in, base_ch, 3, stride=2, padding=1, bias=False),
            _gn(base_ch), nn.SiLU(),
            nn.Dropout2d(0.1),
            nn.Conv2d(base_ch, base_ch * 2, 3, stride=2, padding=1, bias=False),
            _gn(base_ch * 2), nn.SiLU(),
            nn.Dropout2d(0.1),
            nn.Conv2d(base_ch * 2, base_ch * 2, 3, stride=2, padding=1, bias=False),
            _gn(base_ch * 2), nn.SiLU(),
        )
        self.head = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(base_ch * 4 + context_dim, 32),
            nn.SiLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x, ctx=None, return_seg=False):
        B, C, U, V, N = x.shape
        x2d = x.permute(0, 1, 4, 2, 3).reshape(B, C * N, U, V)
        h = self.enc(x2d)
        feat = torch.cat([h.mean(dim=(2, 3)), h.amax(dim=(2, 3))], dim=1)
        if self.ctx_dim > 0:
            if ctx is None:
                ctx = torch.zeros(B, self.ctx_dim, device=x.device, dtype=x.dtype)
            feat = torch.cat([feat, ctx], dim=1)
        logit = self.head(feat).squeeze(-1)
        if return_seg:
            return logit, None
        return logit


def augment_ribbon_batch(Xb, rng, seg_b=None, thick_prob=0.25):
    """Augment a batch of ribbon volumes (B, C, U, V, N) in-place-safe manner.

    - 90-degree rotations around the normal axis (u, v)
    - flips along u and v
    - intensity scale/shift jitter + Gaussian noise on z (ch 0), phase (ch 1), flair (ch 3)
    - thick-slice simulation: smooth along a random (u or v) axis to mimic 2.5-3 mm slice blurring
    """
    X = np.array(Xb, dtype=np.float32, copy=True)
    S = np.array(seg_b, dtype=np.float32, copy=True) if seg_b is not None else None
    B = X.shape[0]
    for i in range(B):
        k_rot = int(rng.integers(0, 4))
        if k_rot:
            X[i] = np.rot90(X[i], k=k_rot, axes=(1, 2))
            if S is not None:
                S[i] = np.rot90(S[i], k=k_rot, axes=(0, 1))
        if rng.random() < 0.5:
            X[i] = X[i, :, ::-1, :, :]
            if S is not None:
                S[i] = S[i, ::-1, :, :]
        if rng.random() < 0.5:
            X[i] = X[i, :, :, ::-1, :]
            if S is not None:
                S[i] = S[i, :, ::-1, :]
        # Intensity jitter on z (and phase/flair if present)
        scale = float(rng.uniform(0.88, 1.12))
        shift = float(rng.uniform(-0.08, 0.08))
        X[i, 0] = X[i, 0] * scale + shift
        X[i, 0] += rng.normal(0.0, 0.04, size=X[i, 0].shape).astype(np.float32)
        if X[i, 2].max() > 0.5:  # phase_present
            X[i, 1] = X[i, 1] * float(rng.uniform(0.9, 1.1))
        if X[i, 4].max() > 0.5:  # flair_present
            X[i, 3] = X[i, 3] * float(rng.uniform(0.9, 1.1))
        # Thick-slice simulation along u or v (downsample 3x and linear-upsample back)
        if rng.random() < thick_prob:
            ax = int(rng.choice([1, 2]))
            sl_step = 3
            if ax == 1:
                sub = X[i, 0:1, ::sl_step, :, :]
                X[i, 0:1] = np.repeat(sub, sl_step, axis=1)[:, :X.shape[2], :, :]
            else:
                sub = X[i, 0:1, :, ::sl_step, :]
                X[i, 0:1] = np.repeat(sub, sl_step, axis=2)[:, :, :X.shape[3], :]
    return (X, S) if S is not None else X


def pretrain_masked_ribbon(model, X_unlabeled, epochs=8, batch_size=64, lr=1.5e-3, seed=0, device=None):
    """Self-supervised masked-patch reconstruction on unlabeled ribbon volumes (training patients only)."""
    if device is None:
        device = select_device()
    if len(X_unlabeled) < 4:
        return model
    model = model.to(device)
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    rng = np.random.default_rng(seed)
    n = len(X_unlabeled)
    for _ in range(int(epochs)):
        perm = rng.permutation(n)
        for start in range(0, n, int(batch_size)):
            idx = perm[start:start + int(batch_size)]
            xb = np.array(X_unlabeled[idx], dtype=np.float32, copy=True)
            target = torch.from_numpy(xb[:, 0]).to(device)  # reconstruct z channel
            # Mask 2-3 random 12x12 blocks in (u, v) across all depth n
            mask = np.zeros((len(idx), xb.shape[2], xb.shape[3], xb.shape[4]), dtype=np.float32)
            for b in range(len(idx)):
                for _m in range(3):
                    u0 = int(rng.integers(0, max(1, xb.shape[2] - 12)))
                    v0 = int(rng.integers(0, max(1, xb.shape[3] - 12)))
                    mask[b, u0:u0 + 12, v0:v0 + 12, :] = 1.0
                    xb[b, 0, u0:u0 + 12, v0:v0 + 12, :] = 0.0
            xt = torch.from_numpy(xb).to(device)
            mt = torch.from_numpy(mask).to(device)
            pred = model.reconstruct(xt)
            loss = ((pred - target) ** 2 * mt).sum() / mt.sum().clamp(min=1.0)
            opt.zero_grad()
            loss.backward()
            opt.step()
    return model


def _dice_loss(logits, targets):
    probs = torch.sigmoid(logits)
    inter = (probs * targets).sum(dim=(1, 2, 3))
    denom = probs.sum(dim=(1, 2, 3)) + targets.sum(dim=(1, 2, 3)) + 1e-5
    return (1.0 - 2.0 * inter / denom).mean()


class Lumos3DClassifier:
    """Single-seed trainer/predictor wrapping Lumos3DRibbonNet, Lumos25DRibbonNet, or Lumos3DCubeNet."""

    def __init__(self, arch="3d_ribbon", seed=0, epochs=25, lr=1.5e-3, weight_decay=1e-2,
                 batch_size=64, pretrain_epochs=0, seg_weight=0.3, channel_mask=None,
                 context_dim=0, device="auto", num_threads=2):
        self.arch = arch
        self.seed = int(seed)
        self.epochs = int(epochs)
        self.lr = float(lr)
        self.weight_decay = float(weight_decay)
        self.batch_size = int(batch_size)
        self.pretrain_epochs = int(pretrain_epochs)
        self.seg_weight = float(seg_weight)
        self.channel_mask = channel_mask
        self.context_dim = int(context_dim)
        self.device_pref = device
        self.num_threads = int(num_threads)
        self.net = None

    def _apply_chan_mask(self, X):
        if self.channel_mask is None:
            return X
        Xm = np.array(X, dtype=np.float32, copy=True)
        for c in range(Xm.shape[1]):
            if not self.channel_mask[c]:
                Xm[:, c] = 0.0
        return Xm

    def _make_net(self, in_ch, cube_ch=13):
        torch.manual_seed(self.seed)
        if self.arch == "3d_ribbon":
            return Lumos3DRibbonNet(in_channels=in_ch, context_dim=self.context_dim)
        if self.arch == "25d_ribbon":
            return Lumos25DRibbonNet(in_channels=in_ch, context_dim=self.context_dim)
        if self.arch == "3d_cube":
            return Lumos3DCubeNet(ribbon_ch=in_ch, cube_ch=cube_ch, context_dim=self.context_dim)
        raise ValueError(f"unknown arch: {self.arch}")

    def fit(self, X_ribbon, y, weights=None, seg_targets=None, seg_valid=None,
            X_cube=None, ctx=None, X_unlabeled=None):
        dev = select_device(self.device_pref, self.num_threads)
        Xr = self._apply_chan_mask(np.asarray(X_ribbon, dtype=np.float32))
        y_arr = np.asarray(y, dtype=np.float32)
        w_arr = np.ones(len(y_arr), dtype=np.float32) if weights is None else np.asarray(weights, dtype=np.float32)

        # Class balancing combined with sample weights
        pos = max(float((y_arr > 0.5).sum()), 1.0)
        neg = max(float((y_arr <= 0.5).sum()), 1.0)
        pos_weight = torch.tensor([neg / pos], dtype=torch.float32, device=dev)

        cube_ch = X_cube.shape[1] if X_cube is not None else 13
        self.net = self._make_net(Xr.shape[1], cube_ch=cube_ch).to(dev)

        if self.pretrain_epochs > 0 and X_unlabeled is not None and self.arch == "3d_ribbon":
            pretrain_masked_ribbon(self.net, self._apply_chan_mask(X_unlabeled), epochs=self.pretrain_epochs, seed=self.seed, device=dev)

        opt = torch.optim.AdamW(self.net.parameters(), lr=self.lr, weight_decay=self.weight_decay)
        rng = np.random.default_rng(self.seed)
        n = len(Xr)
        self.net.train()
        for _ in range(self.epochs):
            perm = rng.permutation(n)
            for start in range(0, n, self.batch_size):
                idx = perm[start:start + self.batch_size]
                if len(idx) < 2:
                    continue
                seg_b = seg_targets[idx] if seg_targets is not None else None
                xb, sb = augment_ribbon_batch(Xr[idx], rng, seg_b=seg_b) if seg_b is not None else (augment_ribbon_batch(Xr[idx], rng), None)
                xt = torch.from_numpy(xb).to(dev)
                yt = torch.from_numpy(y_arr[idx]).to(dev)
                wt = torch.from_numpy(w_arr[idx]).to(dev)
                ct = torch.from_numpy(ctx[idx]).to(dev) if (ctx is not None and self.context_dim > 0) else None

                if self.arch == "3d_cube":
                    xc = torch.from_numpy(np.asarray(X_cube[idx], np.float32)).to(dev)
                    logit, seg_logit = self.net(xt, xc, ct, return_seg=True)
                else:
                    logit, seg_logit = self.net(xt, ct, return_seg=True)

                bce = F.binary_cross_entropy_with_logits(logit, yt, weight=wt, pos_weight=pos_weight)
                loss = bce
                if seg_logit is not None and sb is not None and seg_valid is not None:
                    sv = np.asarray(seg_valid[idx], dtype=bool)
                    if sv.any():
                        s_pred = seg_logit[torch.from_numpy(sv).to(dev)]
                        s_true = torch.from_numpy(sb[sv]).to(dev)
                        loss = loss + self.seg_weight * (F.binary_cross_entropy_with_logits(s_pred, s_true) + _dice_loss(s_pred, s_true))
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.net.parameters(), 2.0)
                opt.step()
        return self

    def logit(self, X_ribbon, X_cube=None, ctx=None, batch_size=32):
        dev = select_device(self.device_pref, self.num_threads)
        self.net.eval()
        Xr = self._apply_chan_mask(np.asarray(X_ribbon, dtype=np.float32))
        out = []
        with torch.no_grad():
            for start in range(0, len(Xr), batch_size):
                xt = torch.from_numpy(Xr[start:start + batch_size]).to(dev)
                ct = torch.from_numpy(ctx[start:start + batch_size]).to(dev) if (ctx is not None and self.context_dim > 0) else None
                if self.arch == "3d_cube":
                    xc = torch.from_numpy(np.asarray(X_cube[start:start + batch_size], np.float32)).to(dev)
                    lg = self.net(xt, xc, ct, return_seg=False)
                else:
                    lg = self.net(xt, ct, return_seg=False)
                out.append(lg.cpu().numpy())
        return np.concatenate(out, axis=0) if out else np.zeros(0, dtype=np.float32)

    def predict_seg_prob(self, X_ribbon, X_cube=None, ctx=None, batch_size=16):
        dev = select_device(self.device_pref, self.num_threads)
        self.net.eval()
        Xr = self._apply_chan_mask(np.asarray(X_ribbon, dtype=np.float32))
        out = []
        with torch.no_grad():
            for start in range(0, len(Xr), batch_size):
                xt = torch.from_numpy(Xr[start:start + batch_size]).to(dev)
                ct = torch.from_numpy(ctx[start:start + batch_size]).to(dev) if (ctx is not None and self.context_dim > 0) else None
                if self.arch == "3d_cube":
                    xc = torch.from_numpy(np.asarray(X_cube[start:start + batch_size], np.float32)).to(dev)
                    _, sg = self.net(xt, xc, ct, return_seg=True)
                else:
                    _, sg = self.net(xt, ct, return_seg=True)
                if sg is not None:
                    out.append(torch.sigmoid(sg).cpu().numpy())
        return np.concatenate(out, axis=0) if out else None


class Lumos3DEnsemble:
    """Multi-seed ensemble of Lumos3DClassifier models, also exposing ensemble std (uncertainty)."""

    def __init__(self, n_seeds=5, base_seed=0, **clf_kwargs):
        self.n_seeds = int(n_seeds)
        self.base_seed = int(base_seed)
        self.clf_kwargs = clf_kwargs
        self.models = []

    def fit(self, X_ribbon, y, **fit_kwargs):
        self.models = []
        for s in range(self.n_seeds):
            m = Lumos3DClassifier(seed=self.base_seed + s * 17, **self.clf_kwargs)
            m.fit(X_ribbon, y, **fit_kwargs)
            self.models.append(m)
        return self

    def logit_and_std(self, X_ribbon, X_cube=None, ctx=None):
        preds = np.stack([m.logit(X_ribbon, X_cube=X_cube, ctx=ctx) for m in self.models], axis=0)
        return preds.mean(axis=0), preds.std(axis=0)

    def logit(self, X_ribbon, X_cube=None, ctx=None):
        return self.logit_and_std(X_ribbon, X_cube=X_cube, ctx=ctx)[0]

    def predict_seg_prob(self, X_ribbon, X_cube=None, ctx=None):
        segs = [m.predict_seg_prob(X_ribbon, X_cube=X_cube, ctx=ctx) for m in self.models]
        segs = [s for s in segs if s is not None]
        return np.mean(segs, axis=0) if segs else None

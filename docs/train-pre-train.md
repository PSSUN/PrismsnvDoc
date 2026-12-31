# Step 2 (Training): RNA Backbone Pretraining

`prismsnv pre_train` builds the RNA backbone and writes encoder-derived latent representations into the finetuning dataset used by `prismsnv snv_effect`.

## Run Command

```bash
prismsnv pre_train -y /path/to/train_config.yaml
```

Positional config path is also supported:

```bash
prismsnv pre_train /path/to/train_config.yaml
```

---

## Key YAML Fields

```yaml
result_folder: ./snv_result

pre_train:
  align:
    pretrain_adata: /path/to/pretrain.h5ad
    finetune_adata: /path/to/finetune.h5ad
    expected_doublet_rate: 0.05
    remove_scrublet: false
    mt_percent: 15
  training:
    num_epochs: 200
    latent_dim: 128
    mu_activation: umi
    use_nb: true
    batch_size: 512
    lr: 0.001
    weight_decay: 1e-5
    kl_warmup_epochs: 20
    beta_max: 3.0
    grad_clip: 5.0
    device: cuda
    hvg_only: false
    batch_key: batch
    batch_emb_dim: 16
    lambda_adv: 1.0
    lambda_adv_warmup_epochs: 10
    disc_hidden_dim: 128
```

### Required Fields

The example follows the packaged template. Template values are explicit choices
and can differ from defaults used when keys are omitted: `hvg_only` is `false`
in the template but defaults to `true` in the CLI, and `lambda_adv` is `1.0` in
the template but defaults to `0.0` when omitted. In both cases the aligned gene
space is the union of highly variable genes (see the note on `hvg_only` in
{ref}`Internal Stages <internal-stages>`). Generate a fresh template with
`prismsnv get_template` when updating an older configuration.

- `pre_train.align.pretrain_adata`
- `pre_train.align.finetune_adata`
- `pre_train.training.num_epochs`

### Common Parameter Recommendations

| Parameter | Typical Start | Notes |
|---|---|---|
| `latent_dim` | 128 | Latent representation size |
| `mu_activation` | `umi` | Decoder mean activation; only `umi` is supported |
| `use_nb` | `true` | Must be `true`; only negative-binomial reconstruction of raw UMI counts is supported |
| `batch_size` | 256–1024 | Adjust by memory budget |
| `kl_warmup_epochs` | 20 | Helps stabilize KL term learning |
| `beta_max` | 3.0 (2.0–4.0) | Final KL weight reached after warmup (default `3.0`); the early-stopping counter only starts once this weight is reached and, when `lambda_adv` > 0, the adversarial ramp has also finished |
| `lambda_adv` | 0.0–1.0 | Adversarial strength for batch-effect mitigation |
| `disc_hidden_dim` | unset | Hidden size of the adversarial discriminator; falls back to `latent_dim` when omitted |
| `mt_percent` | 15 | Alignment QC: drops cells whose mitochondrial read fraction exceeds this threshold (0–100) |

### Note

For pretraining, batch metadata must be stored in:

- `pretrain_adata.obs[batch_key]`

By default, `batch_key` is set to:

- `batch`

So the default expectation is:

- `pretrain_adata.obs["batch"]`

If you use a different field name, set it explicitly in YAML:

```yaml
pre_train:
  training:
    batch_key: sample   # example
```

Behavior note:

- If `pretrain_adata.obs[batch_key]` is missing, batch embedding/adversarial batch removal will not be applied.
- If you introduce external data for pretraining, it is recommended that `pretrain_adata` also includes the data represented in `finetune_adata` (or a sufficiently overlapping distribution), so representation transfer remains stable.
- If you do not want to introduce external data, set both `pretrain_adata` and `finetune_adata` to the same `.h5ad` file.

Alignment QC note:

- `pre_train.align.mt_percent` (default 15) removes cells with a mitochondrial read percentage above the threshold from both `pretrain_adata` and `finetune_adata` before alignment. Mitochondrial genes are recognized by the `MT-` prefix in gene symbols (`var["gene_name"]`, `var["gene_symbol"]`, or `var_names`).
- Set `mt_percent: 100` to keep all cells.

Training dynamics note:

- The KL weight ramps linearly from 0 to `beta_max` over `kl_warmup_epochs`; validation-based early stopping only starts once the full `beta_max` is reached.
- The early-stopping patience is fixed at 50 epochs and is not a YAML option. Each epoch it compares the validation reconstruction loss plus `beta_max ×` validation KL (the adversarial loss is excluded); training stops after 50 consecutive epochs without a lower value, and the best-validation weights are saved. With the template values (`kl_warmup_epochs: 20`, `lambda_adv: 1.0`, `lambda_adv_warmup_epochs: 10`) counting starts at epoch 20. If training ends before counting ever starts (for example, `num_epochs` is smaller than the warmup length), the final model is saved instead.
- `mu_activation` only accepts `umi` (raw UMI counts), and `use_nb` must be `true`. Other values are rejected with a config error.
- `disc_hidden_dim` only takes effect when `lambda_adv` > 0 and `batch_key` has more than one level; when omitted it defaults to `latent_dim`.
- When `lambda_adv` > 0, the adversarial weight ramps linearly from 0 to `lambda_adv` over `lambda_adv_warmup_epochs` (default 10), and the early-stopping counter also waits for this ramp to finish.

---

(internal-stages)=
## Internal Stages

1. Align gene space between pretrain and finetune RNA datasets, removing cells above the `mt_percent` mitochondrial threshold (and doublets, if `remove_scrublet: true`).
2. Train `RNAOnlyBackbone` (VAE with NB reconstruction and optional adversarial branch).
3. Save backbone checkpoint.
4. Encode finetune RNA into `obsm["X_latent"]`.

Additional notes:

- If `hvg_only=true` and `highly_variable` exists, the pretraining step keeps only the genes flagged as highly variable.
- `hvg_only` does not switch training to all genes. The alignment step always restricts both datasets to their own top 10,000 highly variable genes and then takes the union of those genes, regardless of this key. Setting `hvg_only: false` only keeps the union genes that are highly variable in one dataset but not in the other; genes outside the union are never trained on.
- If `batch_key` exists, batch embedding is enabled. With >1 levels, adversarial removal can be enabled too.
- Learning rate uses warmup (10 epochs, fixed) + cosine schedule; early stopping is based on validation loss (patience 50).

---

## Outputs and Downstream Handoff

- `pretrain_aligned.h5ad`
- `finetune_aligned.h5ad`
- `rna_backbone_pretrained.pt`
- `rna_backbone_pretrained.pt.genes.npy`

Downstream usage:

- `finetune_aligned.h5ad` is auto-loaded by `prismsnv snv_effect` from `result_folder`
- `rna_backbone_pretrained.pt` is loaded by `prismsnv snv_effect` when it is present in `result_folder`; its `.genes.npy` sidecar is required to verify RNA feature order. The transferred encoder and decoder stay frozen during SNV training.

---

## Post-run Checks

At minimum, verify:

1. The four key output files exist in `result_folder`.
2. `finetune_aligned.h5ad` contains `obsm["X_latent"]`.
3. Logs do not report major fallback failures for latent precomputation.

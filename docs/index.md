---
layout: landing
---

# PrismSNV

:::{container} landing-lead
Single-cell causal modeling of SNV functional impact in transcriptomic space: quantify how individual somatic mutations displace cell states in a learned RNA latent space.
:::

:::{container} buttons
{doc}`Get Started <getting-started>` [GitHub](https://github.com/xjtu-omics/PrismSNV)
:::

:::{container} pipeline-strip
BAM-to-VCF Calling → SNV-to-Barcode Matrix Construction → RNA Backbone Pretraining → SNV Perturbation Modeling
:::

::::{grid} 1 2 2 2
:gutter: 3

:::{grid-item-card} Getting Started
:link: getting-started
:link-type: doc
Environment setup, required inputs, directory layout, and a pre-run checklist.
:::

:::{grid-item-card} Preprocessing
:link: preprocess-bam2vcf
:link-type: doc
Call SNVs from BAM files and build sparse barcode×SNV matrices (`bam2vcf`, `snv2barcode`).
:::

:::{grid-item-card} Training & Scoring
:link: train-pre-train
:link-type: doc
Pretrain the frozen RNA VAE backbone and estimate counterfactual SNV perturbation effects (`pre_train`, `snv_effect`).
:::

:::{grid-item-card} End-to-End Example
:link: end-to-end
:link-type: doc
Full command sequence from template generation to SNV scoring, with per-step checkpoint checks.
:::

::::

## Reader Guide

- **First time here?** Read in order: {doc}`Introduction <introduction>` → {doc}`Getting Started <getting-started>` → {doc}`Workflow Overview <workflow-overview>` → {doc}`End-to-End Example <end-to-end>`.
- **Already know the workflow?** Jump straight to {doc}`Step 0: Get Config Template <get-template>`, Step 1 ({doc}`BAM-to-VCF <preprocess-bam2vcf>`, {doc}`SNV-to-Barcode <preprocess-snv2barcode>`), or Step 2 ({doc}`Pretrain <train-pre-train>`, {doc}`SNV Effect <train-snv-eff>`).
- **Reference:** {doc}`Outputs and FAQ <outputs-and-faq>` for file purposes and common errors.

---

These pages describe the current PrismSNV 0.1.0 source checkout (reviewed on 2026-12-31), which requires Python 3.12+ and bundles VarScan v2.4.6. Changes in the checkout may precede a published release with the same package version.

:::{toctree}
:hidden:
:maxdepth: 2

introduction
getting-started
workflow-overview
get-template
preprocess-bam2vcf
preprocess-snv2barcode
train-pre-train
train-snv-eff
end-to-end
outputs-and-faq
:::

# Third-Party Notices

**Model usage notice: Research Use Only — Non-Commercial.** The released model and
repository are independently developed and licensed under the **PolyForm
Noncommercial License 1.0.0**; see `LICENSE`, `NOTICE`, and `README.md`. This does
not grant commercial rights to restricted upstream weights or to the released
research model.
The following upstream components are dependencies or references; their own licenses
remain in effect. Verify exact license texts from each project/package release before
publishing or distributing.

| Component | Role | License / notice |
|---|---|---|
| TimesFM (Python package/source) | Optional sequence backbone | Apache-2.0 (package metadata/source repository) |
| TimesFM 3.0 pretrained weights | Optional, **not distributed** | `timesfm-non-commercial-license-v1.0` — non-commercial/non-production use; redistribution of model or derivatives restricted; commercial use may require Google Cloud/BigQuery or separate license |
| TimesFM 2.5 pretrained weights | Optional Apache-2.0-compatible alternative where permitted by upstream | Apache-2.0 per upstream license notice |
| LightGBM | Boundary extrapolation models | MIT |
| scikit-learn | Utilities/evaluation | BSD-3-Clause |
| pandas | Data processing | BSD-3-Clause |
| NumPy | Numerical processing | BSD-3-Clause |
| python-holidays | CN calendar | MIT (verify package metadata) |
| PyYAML | Configuration | MIT |

## Distribution boundaries

- TimesFM 3.0 checkpoint files (`model.safetensors`, etc.) are **never** committed or redistributed by this repository.
- Users must obtain TimesFM weights from the official upstream source and comply with the upstream license terms.
- Public examples should use synthetic data and a license-compatible or mock backend unless the user supplies their own authorized weights.

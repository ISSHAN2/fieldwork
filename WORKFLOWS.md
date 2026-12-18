# Run Fieldwork locally, including ComfyUI
The hosted workspace supports public research, local attachments, title graphics and short title videos. You can also try the fictional sample. This guide covers the separate Python studio for generative rendering. The repo contains the standard-library Python studio and sanitized image/video API prompt graphs. It does not contain model weights, a ComfyUI installation, private runs, or third-party custom-node code.

## Quick start

From the root of this repository run the following command.
```sh
python studio.py
```
Open http://127.0.0.1:8210. Caption-only runs work without a model. To plan rather than publish, set the draft channel and planned date. Nothing publishes automatically.

## Optional GPU setup (Windows portable)
1. Install a compatible [ComfyUI](https://github.com/Comfy-Org/ComfyUI) runtime from its official source. The existing Fieldwork launcher is specifically built for an existing Windows portable layout; other platforms require adapting the launcher.
2. Install the node packages matching the [image graph](graphs/image.json) and [video graph](graphs/video.json). Image generation requires the Krea2 SVDQuant node. Video uses LTX node classes. Check custom-node package compatibility and model licenses from their original distributors; do not install unknown code.
3. Locate the listed model files in the correct model directories of the installed runtime. Image: Krea2-Turbo-SVDQuant-W4A4-rank256-actaware.safetensors, qwen3vl_4b_fp8_scaled.safetensors, qwen_image_vae.safetensors. Video: ltx-2.5-22b-distilled-transformer-w4a8_convrot.safetensors, gemma4-12b-with-proj-ltx-2.5-w4a8_convrot.safetensors, ltx-2.5-video-vae-bf16.safetensors, ltx-2.5-audio-vae-bf16.safetensors, ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors. These names are recovered from the graphs; availability and version compatibility are not independently verified.
4. Set FIELDWORK_COMFYUI_INSTALL to the installed portable folder (the parent containing python_embeded and ComfyUI). In PowerShell:
```powershell
$env:FIELDWORK_COMFYUI_INSTALL = "C:\path\to\ComfyUI_windows_portable"
python studio.py
```
5. Select Caption + image or Caption + image + video. A local job prepares prompts, starts the isolated renderer, validates nodes/models against /object_info, submits to localhost and saves output to the draft. No cloud API or automatic model download occurs. Use the generation queue to inspect failures.
6. The default graph adapters read the repository graphs directly. Optional overrides: FIELDWORK_IMAGE_TEMPLATE (API JSON), FIELDWORK_VIDEO_TEMPLATE (API JSON), FIELDWORK_VIDEO_SOURCE (existing trusted Python builder). Optional CPU writer: FIELDWORK_LLAMACPP and FIELDWORK_GGUF_MODEL.

**Verification boundary:** caption-only jobs, metadata, and graph preparation/validation are tested; actual GPU rendering with these archived workflows has not been verified here. Rendering requires compatible GPU VRAM, model files and node versions. The archived API prompt graphs are not necessarily node-editor layout files. Do not bind the studio or renderer to a public interface.

[Interactive workflow lab](https://github.com/ISSHAN2/design-engineering/tree/main/projects/workflow-lab) · [ComfyUI documentation](https://docs.comfy.org/)

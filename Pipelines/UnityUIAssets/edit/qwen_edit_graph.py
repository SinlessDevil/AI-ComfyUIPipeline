"""Builds a Qwen-Image-Edit-2511 API graph: crop of the mockup -> edited isolated asset on flat gray -> raw PNG.
With remove_bg=True it also appends BiRefNet + GameArtCutoutFinish and saves an RGBA candidate; the edit route
(comfy_run.py) passes remove_bg=False and keys the gray background itself with key_bg.py.
Needs the `qwen_edit`, `qwen_encoder` and `qwen_vae` models (model profile `qwen` or `uiassets`).

Graph "C30" (default since pipeline-v9, 2026-11-27): the VAE is taken off both text encoders and the native-size
latent of the crop is attached with ReferenceLatent + FluxKontextMultiReferenceLatentMethod(index_timestep_zero).
This stopped colour/shape drift in the qwen-graph-ab-01 test. reference_latent=False restores the old graph.
Options:
  lightning=True   Qwen-Image-Edit-2511-Lightning 4-step LoRA (use steps=4, cfg=1): ~7x faster, cleaner, but flatter
                   and more vector-like than 30 steps; for drafts and many quick attempts, not the default.
  pre_upscale='seedvr2'  restore the lanczos-enlarged crop with SeedVR2 3B (one step) before the model sees it;
                   optional for tiny crops (short side < ~64 px) where the model misreads what it is looking at.
"""

LIGHTNING_LORA = 'Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors'
SEEDVR2_MODEL = 'seedvr2_3b_int8_convrot.safetensors'
SEEDVR2_VAE = 'seedvr2_ema_vae_fp16.safetensors'


def build(image_name, crop, prompt, seed, prefix, steps=30, cfg=4.0, megapixels=1.0, finish_mode='alpha_only',
          remove_bg=True, reference_latent=True, lightning=False, pre_upscale=None,
          unet='qwen_image_edit_2511_nvfp4.safetensors'):
    x, y, w, h = crop
    g = {
        '1': {'class_type': 'UNETLoader', 'inputs': {'unet_name': unet, 'weight_dtype': 'default'}},
        '2': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': 'qwen_2.5_vl_7b_nvfp4.safetensors', 'type': 'qwen_image', 'device': 'default'}},
        '3': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'qwen_image_vae.safetensors'}},
        '4': {'class_type': 'LoadImage', 'inputs': {'image': image_name}},
        '5': {'class_type': 'ImageCrop', 'inputs': {'image': ['4', 0], 'width': w, 'height': h, 'x': x, 'y': y}},
        '6': {'class_type': 'ImageScaleToTotalPixels', 'inputs': {'image': ['5', 0], 'upscale_method': 'lanczos', 'megapixels': megapixels, 'resolution_steps': 16}},
        '7': {'class_type': 'TextEncodeQwenImageEditPlus', 'inputs': {'clip': ['2', 0], 'prompt': prompt, 'vae': ['3', 0], 'image1': ['6', 0]}},
        '8': {'class_type': 'TextEncodeQwenImageEditPlus', 'inputs': {'clip': ['2', 0], 'prompt': '', 'vae': ['3', 0], 'image1': ['6', 0]}},
        '9': {'class_type': 'ModelSamplingAuraFlow', 'inputs': {'model': ['1', 0], 'shift': 3.1}},
        '10': {'class_type': 'CFGNorm', 'inputs': {'model': ['9', 0], 'strength': 1.0}},
        '11': {'class_type': 'VAEEncode', 'inputs': {'pixels': ['6', 0], 'vae': ['3', 0]}},
        '12': {'class_type': 'KSampler', 'inputs': {'model': ['10', 0], 'seed': seed, 'steps': steps, 'cfg': cfg, 'sampler_name': 'euler',
                                                     'scheduler': 'simple', 'positive': ['7', 0], 'negative': ['8', 0], 'latent_image': ['11', 0], 'denoise': 1.0}},
        '13': {'class_type': 'VAEDecode', 'inputs': {'samples': ['12', 0], 'vae': ['3', 0]}},
        '14': {'class_type': 'SaveImage', 'inputs': {'images': ['13', 0], 'filename_prefix': prefix + '/raw'}},
    }
    if reference_latent:
        for n in ('7', '8'):
            g[n]['inputs'].pop('vae')
        g['30'] = {'class_type': 'ReferenceLatent', 'inputs': {'conditioning': ['7', 0], 'latent': ['11', 0]}}
        g['31'] = {'class_type': 'ReferenceLatent', 'inputs': {'conditioning': ['8', 0], 'latent': ['11', 0]}}
        g['32'] = {'class_type': 'FluxKontextMultiReferenceLatentMethod', 'inputs': {'conditioning': ['30', 0], 'reference_latents_method': 'index_timestep_zero'}}
        g['33'] = {'class_type': 'FluxKontextMultiReferenceLatentMethod', 'inputs': {'conditioning': ['31', 0], 'reference_latents_method': 'index_timestep_zero'}}
        g['12']['inputs']['positive'] = ['32', 0]
        g['12']['inputs']['negative'] = ['33', 0]
    if lightning:
        g['60'] = {'class_type': 'LoraLoaderModelOnly', 'inputs': {'model': ['1', 0], 'lora_name': LIGHTNING_LORA, 'strength_model': 1.0}}
        g['9']['inputs']['model'] = ['60', 0]
    if pre_upscale == 'seedvr2':
        g['50'] = {'class_type': 'UNETLoader', 'inputs': {'unet_name': SEEDVR2_MODEL, 'weight_dtype': 'default'}}
        g['51'] = {'class_type': 'VAELoader', 'inputs': {'vae_name': SEEDVR2_VAE}}
        g['52'] = {'class_type': 'ImageScaleToTotalPixels', 'inputs': {'image': ['5', 0], 'upscale_method': 'lanczos', 'megapixels': megapixels, 'resolution_steps': 16}}
        g['53'] = {'class_type': 'SeedVR2Preprocess', 'inputs': {'resized_images': ['52', 0]}}
        g['54'] = {'class_type': 'VAEEncodeTiled', 'inputs': {'pixels': ['53', 0], 'vae': ['51', 0], 'tile_size': 512, 'overlap': 128, 'temporal_size': 4096, 'temporal_overlap': 8}}
        g['55'] = {'class_type': 'SeedVR2Conditioning', 'inputs': {'model': ['50', 0], 'vae_conditioning': ['54', 0]}}
        g['56'] = {'class_type': 'KSampler', 'inputs': {'model': ['50', 0], 'seed': seed, 'steps': 1, 'cfg': 1.0, 'sampler_name': 'euler', 'scheduler': 'simple',
                                                        'positive': ['55', 0], 'negative': ['55', 1], 'latent_image': ['54', 0], 'denoise': 1.0}}
        g['57'] = {'class_type': 'VAEDecodeTiled', 'inputs': {'samples': ['56', 0], 'vae': ['51', 0], 'tile_size': 512, 'overlap': 128, 'temporal_size': 4096, 'temporal_overlap': 8}}
        g['58'] = {'class_type': 'SeedVR2PostProcessing', 'inputs': {'images': ['57', 0], 'original_resized_images': ['52', 0], 'color_correction_method': 'lab'}}
        g['6']['inputs']['image'] = ['58', 0]
    elif pre_upscale:
        raise ValueError('unknown pre_upscale ' + str(pre_upscale))
    if remove_bg:
        g.update({
            '20': {'class_type': 'LoadBackgroundRemovalModel', 'inputs': {'bg_removal_name': 'birefnet.safetensors'}},
            '21': {'class_type': 'RemoveBackground', 'inputs': {'bg_removal_model': ['20', 0], 'image': ['13', 0]}},
            '22': {'class_type': 'InvertMask', 'inputs': {'mask': ['21', 0]}},
            '23': {'class_type': 'GameArtCutoutFinish', 'inputs': {'image': ['13', 0], 'alpha': ['22', 0], 'mode': finish_mode, 'blackpoint': 0.01,
                                                                    'whitepoint': 0.99, 'max_iterations': 1000, 'outer_margin': 2, 'edge_width': 1,
                                                                    'min_component_fraction': 0.0}},
            '24': {'class_type': 'JoinImageWithAlpha', 'inputs': {'image': ['23', 0], 'alpha': ['23', 1]}},
            '25': {'class_type': 'SaveImage', 'inputs': {'images': ['24', 0], 'filename_prefix': prefix + '/rgba'}},
        })
    return g

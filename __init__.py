"""Lightweight Save Audio (WAV) custom node for ComfyUI.

Supports 16-bit PCM, 24-bit PCM, and 32-bit IEEE float WAV output using only
Python's standard library + NumPy + PyTorch (no soundfile/torchaudio/ffmpeg needed).
"""

import os
import struct
import uuid
import numpy as np
import torch

import folder_paths

WAVE_FORMAT_PCM = 0x0001
WAVE_FORMAT_IEEE_FLOAT = 0x0003
WAVE_FORMAT_EXTENSIBLE = 0xFFFE

# KSDATAFORMAT_SUBTYPE_PCM / KSDATAFORMAT_SUBTYPE_IEEE_FLOAT (RFC 2361 / Microsoft spec)
SUBFORMAT_PCM = struct.pack(
    "<IHH8s", 0x00000001, 0x0000, 0x0010, b"\x80\x00\x00\xaa\x00\x38\x9b\x71"
)
SUBFORMAT_IEEE_FLOAT = struct.pack(
    "<IHH8s", 0x00000003, 0x0000, 0x0010, b"\x80\x00\x00\xaa\x00\x38\x9b\x71"
)

BIT_DEPTH_OPTIONS = [
    "16-bit PCM",
    "24-bit PCM",
    "32-bit float",
]


def _encode_wav_bytes(samples_ch_first: np.ndarray, sample_rate: int, bit_depth: str) -> bytes:
    """Encode (channels, frames) float32 numpy array into a RIFF/WAVE byte stream."""
    if samples_ch_first.ndim != 2:
        raise ValueError(f"Expected 2D array (channels, frames), got shape {samples_ch_first.shape}")

    channels, num_frames = samples_ch_first.shape
    if channels < 1:
        raise ValueError(f"Invalid channel count: {channels}")
    sr = int(sample_rate)
    if sr < 1:
        raise ValueError(f"Invalid sample rate: {sr}")

    # Replace NaN/Inf safely so the resulting WAV is always valid
    clean = np.nan_to_num(samples_ch_first, nan=0.0, posinf=1.0, neginf=-1.0)
    # Interleave (channels, frames) -> (frames, channels) -> 1D contiguous
    interleaved = np.ascontiguousarray(clean.T, dtype=np.float32).reshape(-1)

    if bit_depth == "16-bit PCM":
        bits_per_sample = 16
        is_float = False
        pcm = np.rint(np.clip(interleaved, -1.0, 1.0) * 32767.0).astype("<i2")
        data_bytes = pcm.tobytes()
    elif bit_depth == "24-bit PCM":
        bits_per_sample = 24
        is_float = False
        pcm32 = np.rint(np.clip(interleaved, -1.0, 1.0) * 8388607.0).astype("<i4")
        # Extract the lowest 3 bytes (little-endian two's complement) per sample
        data_bytes = pcm32.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    elif bit_depth == "32-bit float":
        bits_per_sample = 32
        is_float = True
        # Preserve values outside [-1.0, 1.0] (headroom > 0 dBFS) without clipping
        data_bytes = np.ascontiguousarray(interleaved, dtype="<f4").tobytes()
    else:
        raise ValueError(f"Unsupported bit_depth: {bit_depth}")

    bytes_per_sample = bits_per_sample // 8
    block_align = channels * bytes_per_sample
    byte_rate = sr * block_align
    data_size = len(data_bytes)
    pad_byte = b"\x00" if (data_size & 1) else b""

    use_extensible = channels > 2
    if use_extensible:
        subformat = SUBFORMAT_IEEE_FLOAT if is_float else SUBFORMAT_PCM
        fmt_body = (
            struct.pack(
                "<HHIIHHH",
                WAVE_FORMAT_EXTENSIBLE,
                channels,
                sr,
                byte_rate,
                block_align,
                bits_per_sample,
                22,  # cbSize for WAVEFORMATEXTENSIBLE
            )
            + struct.pack("<HI", bits_per_sample, 0)  # wValidBitsPerSample, dwChannelMask
            + subformat
        )
    elif is_float:
        fmt_body = struct.pack(
            "<HHIIHHH",
            WAVE_FORMAT_IEEE_FLOAT,
            channels,
            sr,
            byte_rate,
            block_align,
            bits_per_sample,
            0,  # cbSize
        )
    else:
        fmt_body = struct.pack(
            "<HHIIHH",
            WAVE_FORMAT_PCM,
            channels,
            sr,
            byte_rate,
            block_align,
            bits_per_sample,
        )

    chunks = [b"fmt ", struct.pack("<I", len(fmt_body)), fmt_body]
    if is_float or use_extensible:
        # RIFF spec requires a 'fact' chunk for non-PCM formats (e.g. IEEE float)
        chunks.extend([b"fact", struct.pack("<II", 4, num_frames)])
    chunks.extend([b"data", struct.pack("<I", data_size), data_bytes, pad_byte])

    body_size = 4 + sum(len(c) for c in chunks)  # "WAVE" + chunks
    if body_size > 0xFFFFFFFF:
        raise ValueError(
            f"WAV file exceeds 4 GiB RIFF limit ({body_size / (1024 ** 3):.2f} GiB). "
            "Reduce duration, sample rate, or bit depth."
        )

    header = b"RIFF" + struct.pack("<I", body_size) + b"WAVE"
    return header + b"".join(chunks)


def _normalize_waveform_tensor(waveform: torch.Tensor) -> torch.Tensor:
    """Normalize input AUDIO waveform tensor to 3D float32 CPU tensor (batch, channels, frames)."""
    if not isinstance(waveform, torch.Tensor):
        waveform = torch.as_tensor(waveform)
    t = waveform.detach().cpu().to(torch.float32)
    if t.ndim == 1:
        t = t.unsqueeze(0).unsqueeze(0)
    elif t.ndim == 2:
        t = t.unsqueeze(0)
    elif t.ndim != 3:
        raise ValueError(
            f"Expected waveform tensor with 1-3 dimensions (B, C, T), got shape {tuple(t.shape)}"
        )
    return t


class SaveAudioWAV:
    """Save ComfyUI AUDIO output as a WAV file (16-bit PCM / 24-bit PCM / 32-bit float)."""

    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
        self.type = "output"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
                "filename_prefix": (
                    "STRING",
                    {
                        "default": "audio/ComfyUI",
                        "tooltip": "保存先のサブフォルダとファイル名プレフィックス（outputフォルダ基準）",
                    },
                ),
                "bit_depth": (
                    BIT_DEPTH_OPTIONS,
                    {
                        "default": "24-bit PCM",
                        "tooltip": (
                            "16-bit PCM: 軽量・高互換 / 24-bit PCM: 高音質標準 / "
                            "32-bit float: 0 dBFS 超過を壊さず保持（DaVinci Resolve 等の編集向け）"
                        ),
                    },
                ),
            }
        }

    RETURN_TYPES = ("AUDIO", "STRING")
    RETURN_NAMES = ("audio", "filepath")
    FUNCTION = "save_wav"
    OUTPUT_NODE = True
    CATEGORY = "audio"
    DESCRIPTION = (
        "Save ComfyUI AUDIO to .wav in 16-bit PCM, 24-bit PCM, or 32-bit float "
        "without external audio library dependencies."
    )

    def save_wav(self, audio, filename_prefix="audio/ComfyUI", bit_depth="24-bit PCM"):
        if not isinstance(audio, dict) or "waveform" not in audio or "sample_rate" not in audio:
            raise ValueError("Invalid AUDIO input: expected dict with 'waveform' and 'sample_rate'.")

        waveform = _normalize_waveform_tensor(audio["waveform"])
        sample_rate = int(audio["sample_rate"])
        batch_size = waveform.shape[0]

        prefix = (filename_prefix or "audio/ComfyUI").strip() or "audio/ComfyUI"
        full_output_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            prefix, self.output_dir
        )

        # Prevent path traversal outside output_dir
        real_out = os.path.realpath(self.output_dir)
        real_target = os.path.realpath(full_output_folder)
        if os.path.commonpath([real_out, real_target]) != real_out:
            raise ValueError(f"filename_prefix escapes output directory: {filename_prefix}")

        os.makedirs(full_output_folder, exist_ok=True)
        ui_subfolder = subfolder.replace("\\", "/")

        ui_results = []
        saved_paths = []

        for b in range(batch_size):
            # Advance counter based on actual .wav files so existing outputs are not overwritten
            while True:
                file_name = f"{filename}_{counter:05}_.wav"
                file_path = os.path.join(full_output_folder, file_name)
                if not os.path.exists(file_path):
                    break
                counter += 1

            samples = waveform[b].numpy()
            wav_bytes = _encode_wav_bytes(samples, sample_rate, bit_depth)

            tmp_path = os.path.join(full_output_folder, f".{file_name}.{uuid.uuid4().hex}.tmp")
            try:
                with open(tmp_path, "wb") as f:
                    f.write(wav_bytes)
                os.replace(tmp_path, file_path)
            except Exception:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                raise

            counter += 1
            saved_paths.append(file_path)
            ui_results.append(
                {
                    "filename": file_name,
                    "subfolder": ui_subfolder,
                    "type": self.type,
                }
            )

        return {
            "ui": {"audio": ui_results},
            "result": (audio, "\n".join(saved_paths)),
        }


NODE_CLASS_MAPPINGS = {
    "SaveAudioWAV": SaveAudioWAV,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveAudioWAV": "Save Audio (WAV)",
}

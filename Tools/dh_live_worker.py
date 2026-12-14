"""Persistent DH_live Mini renderer for the Masal server (local, CPU, no network).

Run with the DH_live venv's Python, from anywhere:
    python dh_live_worker.py --upstream <DH_live checkout> --avatar <prepared assets dir>
It loads the pinned weights once, then reads one JSON request per stdin line:
    {"wav": "<16 kHz mono PCM16 wav>", "out": "<frame folder>"}
and answers one JSON line: {"ok": true, "frames": N, "seconds": T} or {"ok": false, "error": "..."}.
Frames are JPEGs written one by one (see Renderer.render), exactly ceil(duration*25)
phone frames, so a client can show frame floor(audio_time*25) while it plays the audio.
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

PINNED = "4467e97cd97194c2c54762043cf121c6d313db12"
WEIGHTS = {
    "checkpoint/DINet_mini/epoch_40_new.pth": "1730b121d97c3f9429eace07cbf454d1b2862b76eeb32b84af8b028c6f5759b9",
    "checkpoint/lstm/lstm_model_epoch_325.pkl": "aa85f6973b541f1bd3075301ed9fd000d4556858ceb0948afd9766874db15b67",
}
FPS = 25
MOUTH_GAIN = float(os.environ.get("MASAL_DH_MOUTH", "1.2"))
CHUNK = 25  # one second of phone video per H.264 chunk
OUT_W, OUT_H = 360, 640
WATCH_W, WATCH_H = 240, 426


class Renderer:
    def __init__(self, upstream: Path, avatar: Path):
        revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain",
                                         "--untracked-files=no"], text=True).strip()
        if revision != PINNED or dirty:
            raise SystemExit(f"Use the unmodified DH_live revision {PINNED}")
        for name, digest in WEIGHTS.items():
            with (upstream / name).open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise SystemExit(f"Unexpected weight digest: {name}")
        os.environ["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
        os.environ.pop("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", None)
        os.chdir(upstream)
        sys.path.insert(0, str(upstream))
        import cv2
        import numpy as np
        import torch
        from talkingface.model_utils import LoadAudioModel, Audio2bs, device
        from talkingface.data.few_shot_dataset import get_image
        from talkingface.render_model_mini import RenderModel_Mini
        from mini_live.render import create_render_model
        torch.set_num_threads(max(2, (os.cpu_count() or 4) - 2))
        self.cv2, self.np, self.torch, self.device, self.Audio2bs = cv2, np, torch, device, Audio2bs
        self.audio_model = LoadAudioModel("checkpoint/lstm/lstm_model_epoch_325.pkl")
        self.mini = RenderModel_Mini()
        self.mini.loadModel("checkpoint/DINet_mini/epoch_40_new.pth")
        with gzip.open(avatar / "combined_data.json.gz", "rt", encoding="utf-8") as f:
            data = json.load(f)
        json_data = data["json_data"]
        self.model_size = data.get("size", 184)
        standard = self.model_size * 2
        self.out_size = (standard, standard)
        self.gl = create_render_model(self.out_size, floor=20)
        ref = np.array(data["ref_data"], dtype=np.float32).reshape([1, -1])[:, :64]
        self.mini.net.infer_model.ref_in_feature = torch.from_numpy(ref).float().to(device)
        cap = cv2.VideoCapture(str(avatar / "01.mp4"))
        source_w, source_h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frames, rects, std_imgs, std_v = [], [], [], []
        for index in range(min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), len(json_data))):
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
            rect = json_data[index]["rect"]
            # Keep only a small contiguous RGB copy at output size; the face is pasted at that scale.
            frames.append(np.ascontiguousarray(cv2.resize(frame[:, :, :3], (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)))
            rects.append(rect)
            std_imgs.append(get_image(frame, rect, input_type="image", resize=standard))
            std_v.append(np.array(json_data[index]["points"][16:]).reshape(-1, 2) * 2)
        cap.release()
        mats = [np.array(i["points"][:16]).reshape(4, 4) * 2 for i in json_data[:len(frames)]]
        # Ping-pong the template so the head never jumps back to frame 0.
        self.frames = frames + frames[::-1]
        self.rects = rects + rects[::-1]
        self.std_imgs = std_imgs + std_imgs[::-1]
        self.std_v = np.array(std_v + std_v[::-1])
        self.mats = mats + mats[::-1]
        verts = [list(map(float, line[2:].split())) for line in data["face3D_obj"] if line.startswith("v ")]
        face = np.array(verts).reshape(-1, 5)
        self.gl.GenVBO(face)
        texture = cv2.imread(str(upstream / "mini_live/bs_texture_halfFace.png"))
        texture = cv2.cvtColor(texture, cv2.COLOR_BGR2RGB)
        self.blendshape = texture[:6, :209].astype(float) / 255. * 2.0 - 1.0
        self.scale = (OUT_W / source_w, OUT_H / source_h)

    def render(self, wav: Path, out: Path) -> int:
        """Write JPEG frames into ``out`` as they are made, so a reply can play while it renders.

        out/c/<k>.mp4: phone chunk k, silent H.264 360x640 25 FPS, frames 25k..25k+24, each
        chunk starts with a keyframe; out/c/list.csv lists the chunks that are complete. out/w/<n>.jpg: 240x426 watch frame n (12.5 FPS, every
        second frame). Files appear atomically (rename); out/done holds the frame count.
        Creating out/cancel stops the render early.
        """
        cv2, np, torch = self.cv2, self.np, self.torch
        with wave.open(str(wav), "rb") as source:
            if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, 16000):
                raise ValueError("need mono 16 kHz PCM16 WAV")
            duration = source.getnframes() / 16000
        if not 0.2 <= duration <= 60:
            raise ValueError("audio length out of range")
        expected = math.ceil(duration * FPS)
        phone, watch = out / "c", out / "w"
        phone.mkdir(parents=True, exist_ok=True)
        watch.mkdir(parents=True, exist_ok=True)
        # One encoder for the whole reply; the segment muxer closes a 1 s MP4 per keyframe and
        # appends its name to c/list.csv only once that file is complete.
        encoder = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-nostdin", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{OUT_W}x{OUT_H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
             "-preset", "faster", "-crf", "28", "-threads", "2", "-g", str(CHUNK), "-keyint_min", str(CHUNK),
             "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-f", "segment", "-segment_time", str(CHUNK / FPS),
             "-segment_format", "mp4", "-segment_format_options", "movflags=+faststart",
             "-reset_timestamps", "1", "-segment_list", str(phone / "list.csv"), "-segment_list_type", "csv",
             str(phone / "%d.mp4")],
            stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        def close_chunk():
            if encoder.stdin and not encoder.stdin.closed:
                encoder.stdin.close()
            encoder.wait(timeout=30)

        def publish(folder: Path, number: int, data: bytes):
            temp = folder / f"{number}.tmp"
            temp.write_bytes(data)
            os.replace(temp, folder / f"{number}.jpg")

        def emit(number: int, image):
            encoder.stdin.write(np.ascontiguousarray(image).tobytes())
            if number % 2 == 0:
                small = cv2.resize(image, (WATCH_W, WATCH_H), interpolation=cv2.INTER_AREA)
                publish(watch, number // 2,
                        cv2.imencode(".jpg", small[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 70])[1].tobytes())

        # Upstream's demo scales mouth motion by 0.5 (tuned for Mandarin); Turkish needs more.
        bs_array = self.Audio2bs(str(wav), self.audio_model)[5:] * MOUTH_GAIN
        try:
            written = self._frames(bs_array, expected, out, emit)
        finally:
            close_chunk()
        if not (out / "cancel").exists():
            (out / "done").write_text(str(written), encoding="ascii")
        return written

    def _frames(self, bs_array, expected, out, emit) -> int:
        cv2, np, torch = self.cv2, self.np, self.torch
        last_valid = np.zeros([12], dtype=np.float32)
        last = None
        written = 0
        for index in range(min(len(bs_array), expected)):
            if (out / "cancel").exists():
                return written
            frame_index = index % len(self.mats)
            bs = np.zeros([12], dtype=np.float32)
            bs[:6] = bs_array[index, :6]
            verts = (self.blendshape * bs[:6].reshape(6, 1, 1)).sum(axis=0)
            y_bias = verts[4, 1] - verts[5, 1]
            if y_bias > 0 or y_bias < -45:
                bs = bs * 0.5 + last_valid * 0.5
            else:
                last_valid = bs.copy()
            buffer = self.std_v[frame_index, :, :2].copy() / self.model_size - 1
            rgba = self.gl.render2cv(buffer, out_size=self.out_size, mat_world=self.mats[frame_index], bs_array=bs)
            rgba = rgba[::2, ::2, :]
            gl_tensor = torch.from_numpy(rgba / 255.).float().permute(2, 0, 1).unsqueeze(0)
            source = cv2.resize(self.std_imgs[frame_index], (self.model_size, self.model_size))
            source = torch.from_numpy(source / 255.).float().permute(2, 0, 1).unsqueeze(0)
            with torch.inference_mode():
                warped = self.mini.interface(source.to(self.device), gl_tensor.to(self.device))
            face = (warped.squeeze(0).cpu().float().numpy().transpose(1, 2, 0) * 255.0).clip(0, 255).astype(np.uint8)
            x0, y0, x1, y1 = self.rects[frame_index]
            sx, sy = self.scale
            x0, x1, y0, y1 = round(x0 * sx), round(x1 * sx), round(y0 * sy), round(y1 * sy)
            image = self.frames[frame_index].copy()
            image[y0:y1, x0:x1] = cv2.resize(face[:, :, :3], (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
            last = image
            emit(written, image)
            written += 1
        # The audio model drops a few edge frames: hold the last face so the frames cover all audio.
        while written < expected and last is not None:
            emit(written, last)
            written += 1
        return written


def main():
    if os.name == "nt":  # above normal, like the server: replies must not wait for other busy work
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x8000)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--upstream", type=Path, required=True)
    cli.add_argument("--avatar", type=Path, required=True)
    args = cli.parse_args()
    reply = sys.stdout
    sys.stdout = sys.stderr  # upstream prints progress; keep the protocol channel clean
    renderer = Renderer(args.upstream.resolve(), args.avatar.resolve())
    print(json.dumps({"ready": True}), file=reply, flush=True)
    for line in sys.stdin:
        started = time.monotonic()
        try:
            request = json.loads(line)
            frames = renderer.render(Path(request["wav"]).resolve(), Path(request["out"]).resolve())
            answer = {"ok": True, "frames": frames, "seconds": round(time.monotonic() - started, 3)}
        except Exception as exc:  # report and keep serving
            answer = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]}
        print(json.dumps(answer), file=reply, flush=True)


if __name__ == "__main__":
    main()

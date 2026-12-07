"""Download pinned public speech weights to the local instance directory."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path

import requests


WHISPER = "Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/"
PIPER = "rhasspy/piper-voices/resolve/7e394cbe8861b97c4b4bccbae60f2ce57dcd916f/"
VOICES = {
    "en/en_US/lessac/medium/": "en_US-lessac-medium",
    "hi/hi_IN/pratham/medium/": "hi_IN-pratham-medium",
    "ta/ta_IN/google/medium/": "ta_IN-google-medium",
}
SHA256 = {
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    "en_US-lessac-medium.onnx": "5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f",
    "hi_IN-pratham-medium.onnx": "169964b0871667f6793416d4b35e97357a68ba1ad01df8580c28048989ee7693",
    "ta_IN-google-medium.onnx": "1a2c7e0e2aa79dc5992dd4c09a49e780d6604faa71b9e2219d0ea863c760f523",
}


def verified(path, expected):
    if not path.is_file() or not path.stat().st_size:
        return False
    if expected is None:
        return True
    with path.open("rb") as model:
        return hashlib.file_digest(model, "sha256").hexdigest() == expected


def download(relative_url, destination):
    expected = SHA256.get(destination.name)
    if verified(destination, expected):
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    with requests.get(
        "https://huggingface.co/" + relative_url, headers=headers, stream=True, timeout=(10, 90),
    ) as response:
        content_range = response.headers.get("Content-Range", "")
        if response.status_code == 416 and content_range == f"bytes */{offset}" and verified(partial, expected):
            partial.replace(destination)
            return
        response.raise_for_status()
        if response.status_code == 206 and not content_range.startswith(f"bytes {offset}-"):
            raise ValueError(f"Unexpected resume offset for {destination.name}: {content_range}")
        with partial.open("ab" if response.status_code == 206 else "wb") as output:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                output.write(chunk)
    if not verified(partial, expected):
        partial.unlink()
        raise ValueError(f"Checksum mismatch for {destination.name}. Run the download again.")
    partial.replace(destination)
    print(f"{destination.name}: {destination.stat().st_size:,} bytes", flush=True)


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--output", default="instance/models")
    args = command.parse_args()
    root = Path(args.output)
    files = [
        (WHISPER + name, root / "whisper" / name)
        for name in ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
    ]
    for path, voice in VOICES.items():
        files.extend([
            (PIPER + path + voice + ".onnx", root / "voices" / (voice + ".onnx")),
            (PIPER + path + voice + ".onnx.json", root / "voices" / (voice + ".onnx.json")),
            (PIPER + path + "MODEL_CARD", root / "voices" / (voice + ".MODEL_CARD")),
        ])
    with ThreadPoolExecutor(max_workers=5) as executor:
        pending = [executor.submit(download, url, path) for url, path in files]
        for task in pending:
            task.result()


if __name__ == "__main__":
    main()

"""Small loopback-only translation bridge for Zotero Offline Translate.

This bridge talks directly to CTranslate2 and SentencePiece.  It deliberately
does not import the full Argos Translate stack (which would pull in Torch,
spaCy, and Stanza), and it never downloads anything at runtime.  Bind only to
127.0.0.1 so the service is not exposed on a LAN.
"""

from __future__ import annotations

import json
import os
import re
from threading import RLock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = int(os.environ.get("ZOTERO_OFFLINE_PORT", "39281"))
MAX_TEXT_BYTES = 1_000_000
MODEL_ROOT = ROOT / "models"
GLOSSARY_PATH = ROOT / "offline-bridge" / "physics-glossary.json"
try:
    BEAM_SIZE = max(1, min(5, int(os.environ.get("ZOTERO_OFFLINE_BEAM_SIZE", "4"))))
except ValueError:
    BEAM_SIZE = 4


def _load_glossary() -> list[dict[str, Any]]:
    try:
        with GLOSSARY_PATH.open(encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _canonicalize(text: str, language: str) -> str:
    """Normalize domain phrases before inference without touching equations."""
    for item in sorted(_load_glossary(), key=lambda value: len(str(value.get(language, ""))), reverse=True):
        canonical = str(item.get(language, "")).strip()
        if not canonical:
            continue
        aliases = [canonical] + [str(value).strip() for value in item.get(f"{language}_aliases", [])]
        for alias in sorted({value for value in aliases if value}, key=len, reverse=True):
            flags = re.IGNORECASE if language == "en" else 0
            text = re.sub(re.escape(alias), canonical, text, flags=flags)
    return text


class LocalTranslator:
    """Lazy CPU translators for the two bundled language directions."""

    def __init__(self) -> None:
        self._loaded: dict[str, tuple[Any, Any]] = {}
        self._lock = RLock()

    def _package_dir(self, source: str, target: str) -> Path:
        pair = MODEL_ROOT / f"{source}_{target}"
        candidates = sorted(
            path for path in pair.glob("*/model") if (path / "model.bin").exists()
        )
        if not candidates:
            raise RuntimeError(
                f"没有找到 {source}->{target} 离线模型。请运行 "
                "scripts\\setup-offline.ps1 -InstallModels。"
            )
        return candidates[0].parent

    def _get(self, source: str, target: str) -> tuple[Any, Any]:
        key = f"{source}->{target}"
        with self._lock:
            if key not in self._loaded:
                try:
                    import ctranslate2
                    import sentencepiece as spm

                    package_dir = self._package_dir(source, target)
                    processor = spm.SentencePieceProcessor(
                        model_file=str(package_dir / "sentencepiece.model")
                    )
                    translator = ctranslate2.Translator(
                        str(package_dir / "model"),
                        device="cpu",
                        inter_threads=1,
                        intra_threads=1,
                        compute_type="int8",
                    )
                    self._loaded[key] = (processor, translator)
                except Exception as exc:
                    raise RuntimeError(
                        "离线翻译运行时或模型加载失败。请运行 "
                        "scripts\\setup-offline.ps1 -InstallModels。"
                    ) from exc
            return self._loaded[key]

    @staticmethod
    def _split_sentences(text: str) -> list[str]:
        # Keep punctuation with the sentence while avoiding a heavyweight SBD
        # package.  Newlines are handled by the caller so paragraph layout is
        # preserved in Zotero's popup and annotations.
        return [
            part
            for part in re.split(r"(?<=[.!?。！？；;])\s+", text)
            if part
        ]

    def translate(self, text: str, source: str, target: str) -> str:
        text = _canonicalize(text, source)
        processor, translator = self._get(source, target)
        output: list[str] = []
        for line in text.splitlines(keepends=True):
            newline = "\n" if line.endswith("\n") else ""
            content = line[:-1] if newline else line
            if not content.strip():
                output.append(line)
                continue
            translated_parts: list[str] = []
            for sentence in self._split_sentences(content):
                tokens = processor.encode(sentence, out_type=str)
                result = translator.translate_batch(
                    [tokens],
                    beam_size=BEAM_SIZE,
                    max_batch_size=256,
                )[0].hypotheses[0]
                translated = processor.decode(result)
                translated = translated.replace("▁", " ").replace("_", " ")
                if translated.startswith(" "):
                    translated = translated[1:]
                translated = _canonicalize(translated, target)
                translated_parts.append(translated)
            output.append(" ".join(translated_parts) + newline)
        return "".join(output)


LOCAL_TRANSLATOR = LocalTranslator()


def _normalise_language(code: str | None) -> str:
    return (code or "").strip().lower().split("-")[0]


def _detect_language(text: str) -> str:
    cjk = sum("\u3400" <= ch <= "\u9fff" for ch in text)
    latin = sum(ch.isascii() and ch.isalpha() for ch in text)
    return "zh" if cjk > latin else "en"


def _translate(text: str, source: str, target: str) -> str:
    source = _normalise_language(source)
    target = _normalise_language(target)
    if source in {"", "auto"}:
        source = _detect_language(text)
    if target in {"", "auto"}:
        target = "zh"
    if source == target:
        return text
    if {source, target} != {"en", "zh"}:
        raise ValueError("当前离线引擎只安装英↔中方向；请先选择 en 或 zh。")
    result = LOCAL_TRANSLATOR.translate(text, source, target)
    if not result:
        raise RuntimeError("离线引擎返回了空结果。")
    return result


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "ZoteroOfflineTranslate/0.1"

    def _reply(self, status: int, payload: dict[str, Any]) -> None:
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/health":
            self._reply(404, {"error": "not found"})
            return
        try:
            pairs = []
            for source, target in (("en", "zh"), ("zh", "en")):
                try:
                    LOCAL_TRANSLATOR._package_dir(source, target)
                    pairs.append(f"{source}->{target}")
                except Exception:
                    pass
            self._reply(
                200,
                {
                    "ok": True,
                    "ready": bool(pairs),
                    "engine": "CTranslate2 CPU",
                    "device": "cpu",
                    "pairs": pairs,
                },
            )
        except RuntimeError as exc:
            self._reply(200, {"ok": True, "ready": False, "error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/translate":
            self._reply(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_TEXT_BYTES:
                raise ValueError("请求文本为空或超过 1 MB 限制。")
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            text = str(data.get("q", ""))
            if not text.strip():
                raise ValueError("请求文本为空。")
            result = _translate(text, data.get("source"), data.get("target"))
            self._reply(
                200,
                {
                    "translatedText": result,
                    "offline": True,
                    "engine": "CTranslate2 CPU",
                },
            )
        except ValueError as exc:
            self._reply(422, {"error": str(exc)})
        except RuntimeError as exc:
            self._reply(503, {"error": str(exc)})
        except Exception as exc:  # keep details local and concise
            self._reply(500, {"error": f"本地翻译服务错误：{exc}"})

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{self.log_date_time_string()}] {fmt % args}", flush=True)


def main() -> None:
    print(f"Zotero Offline Translate listening on http://{HOST}:{PORT}")
    print(f"Model directory: {ROOT / 'models'}")
    print("CPU-only, loopback-only, no network downloads. Press Ctrl+C to stop.")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping local translation bridge.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

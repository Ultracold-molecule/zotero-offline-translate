import { getPref } from "../../utils/prefs";
import { TranslateService } from "./base";

/** Local-only LibreTranslate-compatible bridge on 127.0.0.1. */
const translate = <TranslateService["translate"]>async function (data) {
  const endpoint =
    (getPref("offline.endpoint") as string) ||
    "http://127.0.0.1:39281/translate";
  const source = (data.langfrom || "auto").split("-")[0];
  const target = (data.langto || "zh-CN").split("-")[0];

  const xhr = await Zotero.HTTP.request("POST", endpoint, {
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ q: data.raw, source, target, format: "text" }),
    responseType: "json",
  });

  if (xhr?.status !== 200) {
    const detail = xhr?.response?.error || xhr?.status || "unknown error";
    throw `Local bridge error: ${detail}`;
  }
  if (xhr.response?.error) {
    throw `Local bridge error: ${xhr.response.error}`;
  }
  if (!xhr.response?.translatedText) {
    throw "Local bridge returned no translation";
  }
  data.result = xhr.response.translatedText;
};

export const Offline: TranslateService = {
  id: "offline",
  type: "sentence",
  helpUrl:
    "https://github.com/argosopentech/argos-translate#argos-translate",
  translate,
  config(settings) {
    settings.addTextSetting({
      prefKey: "offline.endpoint" as any,
      nameKey: "service-offline-dialog-endPoint" as any,
      placeholder: "http://127.0.0.1:39281/translate",
    });
  },
  requireExternalConfig: true,
};

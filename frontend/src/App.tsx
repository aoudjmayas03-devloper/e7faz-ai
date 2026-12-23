import { useState } from "react";

type Language = "ar" | "fr" | "en";

type OCRResult = {
  text: string;
  lines: string[];
  confidence: number | null;
  line_count: number;
  language: Language;
};

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

const copy = {
  ar: {
    eyebrow: "مساعدك الذكي للمراجعة",
    title: "احفظ",
    intro: "حوّل صورة الدرس إلى نص قابل للمراجعة، ثم صحّح النص قبل أن نضيف التدريب الصوتي.",
    upload: "اختر صورة الدرس",
    language: "لغة الدرس",
    extract: "استخراج النص",
    working: "جارٍ استخراج النص...",
    result: "النص المستخرج — يمكنك تعديله",
    empty: "سيظهر النص المستخرج هنا.",
    ready: "اختر صورة واضحة لصفحة مطبوعة (JPEG أو PNG أو WEBP، حتى 5 ميغابايت).",
    error: "تعذّر استخراج النص. تأكد من تشغيل الخادم وتثبيت محرك OCR.",
    success: "اكتمل استخراج النص. راجعه وصحّح أي أخطاء قبل المتابعة.",
  },
  fr: {
    eyebrow: "Votre assistant de révision",
    title: "E7FAZ",
    intro: "Transformez une photo de votre leçon en texte modifiable. Vérifiez le texte avant d'ajouter l'entraînement vocal.",
    upload: "Choisir une image",
    language: "Langue de la leçon",
    extract: "Extraire le texte",
    working: "Extraction en cours...",
    result: "Texte extrait — modifiable",
    empty: "Le texte extrait apparaîtra ici.",
    ready: "Choisissez une page imprimée nette (JPEG, PNG ou WEBP, 5 Mo maximum).",
    error: "Extraction impossible. Vérifiez le serveur et l'installation du moteur OCR.",
    success: "Extraction terminée. Relisez et corrigez le texte avant de continuer.",
  },
  en: {
    eyebrow: "Your revision assistant",
    title: "E7FAZ",
    intro: "Turn a photo of your lesson into editable text. Review the text before we add voice practice.",
    upload: "Choose lesson image",
    language: "Lesson language",
    extract: "Extract text",
    working: "Extracting text...",
    result: "Extracted text — editable",
    empty: "Extracted text will appear here.",
    ready: "Choose a clear printed page (JPEG, PNG, or WEBP, up to 5 MB).",
    error: "Text extraction failed. Check the API server and OCR engine installation.",
    success: "Extraction finished. Review and correct the text before continuing.",
  },
};

export default function App() {
  const [language, setLanguage] = useState<Language>("ar");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const t = copy[language];
  const rtl = language === "ar";

  async function extractText() {
    if (!file) return;
    setBusy(true);
    setStatus("");
    const form = new FormData();
    form.append("file", file);
    form.append("language", language);

    try {
      const response = await fetch(`${API_URL}/api/v1/ocr/extract`, {
        method: "POST",
        body: form,
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(typeof payload.detail === "string" ? payload.detail : t.error);
      }
      const result = payload.result as OCRResult;
      setText(result.text);
      setStatus(t.success);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : t.error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page" dir={rtl ? "rtl" : "ltr"}>
      <section className="workspace">
        <header className="topbar">
          <div className="brand">احفظ <span>| E7FAZ</span></div>
          <label className="language-picker">
            <span>{t.language}</span>
            <select value={language} onChange={(event) => {
              setLanguage(event.target.value as Language);
              setText("");
              setStatus("");
            }}>
              <option value="ar">العربية</option>
              <option value="fr">Français</option>
              <option value="en">English</option>
            </select>
          </label>
        </header>

        <section className="hero">
          <p className="eyebrow">{t.eyebrow}</p>
          <h1>{t.title}</h1>
          <p className="intro">{t.intro}</p>
        </section>

        <section className="panel">
          <h2>{t.upload}</h2>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setText("");
              setStatus("");
            }}
          />
          <p className="hint">{t.ready}</p>
          {file && <p className="file-name">{file.name} · {(file.size / 1024 / 1024).toFixed(2)} MB</p>}
          <button type="button" disabled={!file || busy} onClick={extractText}>
            {busy ? t.working : t.extract}
          </button>
          {status && <p className="status" role="status">{status}</p>}
        </section>

        <section className="panel">
          <h2>{t.result}</h2>
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={t.empty}
            rows={10}
            spellCheck
          />
          <p className="hint">{language === "ar" ? "تأكد من صحة النص قبل بدء التدريب." : language === "fr" ? "Vérifiez le texte avant de commencer l'entraînement." : "Check the text before starting practice."}</p>
        </section>

        <footer>العربية · Français · English</footer>
      </section>
    </main>
  );
}

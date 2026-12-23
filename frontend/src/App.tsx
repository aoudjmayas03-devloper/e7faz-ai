import { useEffect, useRef, useState } from "react";

type Language = "ar" | "fr" | "en";
type OCRResult = { text: string; lines: string[]; confidence: number | null; line_count: number; language: Language };
type ErrorCategory = { type: string; severity: string; expected: string; spoken: string; explanation: string };
type Evaluation = { score: number; score_type?: string; requires_manual_review?: boolean; score_explanation?: string; matched: string[]; missing: string[]; different: { expected: string; spoken: string }[]; inserted: string[]; error_categories?: ErrorCategory[]; error_summary?: { critical: number; major: number; review: number; minor: number }; spelling_review_count?: number; notice: string };
type ReviewDimension = { dimension: "negations" | "scientific_terms" | "numeric_facts"; matches: boolean; missing: string[]; unexpected: string[] };
type Capabilities = { literal_evaluation: { dependencies_detected: boolean; runtime_tested: boolean }; ocr: { dependencies_detected: boolean; runtime_tested: boolean }; speech: { dependencies_detected: boolean; runtime_tested: boolean }; semantic_review: { dependencies_detected: boolean; runtime_tested: boolean }; note: string };
type SemanticResult = { similarity: number; review_dimensions: ReviewDimension[]; critical_markers_match: boolean; missing_critical_markers: string[]; unexpected_critical_markers: string[]; requires_manual_review: boolean; review_recommendation: string; review_explanation: string; is_correct: null; notice: string };

const API_URL = (import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "")).replace(/\/+$/, "");

async function fetchWithTimeout(
  input: RequestInfo | URL,
  init: RequestInit = {},
  timeoutMs = 120_000,
): Promise<Response> {
  try {
    // AbortSignal.timeout remains active while the response body is consumed,
    // not only until fetch receives the response headers.
    return await fetch(input, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      throw new Error("request-timeout");
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("request-timeout");
    }
    throw error;
  }
}

function isRequestTimeout(error: unknown): boolean {
  return error instanceof Error && (
    error.message === "request-timeout" ||
    (error instanceof DOMException &&
      (error.name === "AbortError" || error.name === "TimeoutError"))
  );
}

const copy = {
  ar: {
    eyebrow: "مساعدك الذكي للمراجعة", title: "احفظ",
    intro: "حوّل صورة الدرس إلى نص، راجعه، ثم سجّل تسميعك لتحصل على مقارنة أولية.",
    diagnosticsTitle: "حالة خدمات الخادم", diagnosticRefresh: "إعادة الفحص", diagnosticLoading: "جارٍ فحص إعدادات الخدمات...", diagnosticUnavailable: "تعذّر جلب حالة الخدمات. تحقق من اتصال الخادم.", diagnosticReady: "المقارنة الحرفية متاحة", diagnosticMissing: "الاعتماديات غير مكتملة", diagnosticUnverified: "الاعتماديات موجودة؛ تشغيل النموذج لم يُتحقق منه", diagnosticOcr: "استخراج النص (OCR)", diagnosticSpeech: "تحويل الصوت إلى نص", diagnosticSemantic: "المراجعة الدلالية", diagnosticLiteral: "المقارنة الحرفية", diagnosticNote: "هذا الفحص لا يختبر تنزيل أوزان النماذج أو دقتها أو جاهزيتها الفعلية.",
    upload: "1. صورة الدرس", previewLabel: "معاينة الصورة المختارة", language: "لغة الدرس", choose: "اختر صورة الدرس", extract: "استخراج النص", working: "جارٍ استخراج النص...",
    result: "2. النص المرجعي — يمكنك تعديله", empty: "سيظهر النص المستخرج هنا.",
    ready: "اختر صفحة مطبوعة واضحة (JPEG أو PNG أو WEBP، حتى 5 ميغابايت).",
    recordingLimitReached: "تم إيقاف التسجيل تلقائياً بعد دقيقتين. يمكنك الآن تحويله إلى نص.", start: "بدء التسجيل", stop: "إيقاف التسجيل", recording: "التسجيل جارٍ...", listen: "التسجيل جاهز",
    practice: "3. التسميع", transcribe: "تحويل التسجيل إلى نص وتقييمه", processing: "جارٍ تحليل التسجيل...",
    score: "نسبة تطابق الكلمات حرفياً", scoreNote: "هذه النسبة تقيس تطابق الكلمات فقط، ولا تثبت فهم الدرس أو صحة المعنى. راجع الاختلافات والمصطلحات العلمية.", matched: "كلمات متطابقة", missing: "كلمات ناقصة", different: "اختلافات", inserted: "كلمات إضافية",
    noReference: "أضف النص المرجعي أولاً.", micError: "تعذّر الوصول إلى الميكروفون. تحقق من إذن المتصفح وأنه غير مستخدم من تطبيق آخر.", micDenied: "تم رفض إذن الميكروفون. اسمح للموقع باستخدام الميكروفون من إعدادات المتصفح.", micUnsupported: "التسجيل غير مدعوم في هذا المتصفح أو السياق. افتح الموقع عبر HTTPS أو استخدم متصفحاً حديثاً.",
    extractError: "تعذّر استخراج النص. تحقق من تشغيل الخادم ومحرك OCR.",
    languageMismatch: "تنبيه: اللغة المكتشفة في التسجيل تختلف عن لغة الدرس المختارة. راجع النص يدوياً قبل التقييم.",
    languageDetectionNote: "اكتشاف اللغة آلي وقد يخطئ، خصوصاً في التسجيلات القصيرة أو غير الواضحة. راجع النص بنفسك.",
    speechError: "تعذّر تحويل الصوت. تأكد من تثبيت محرك التعرف على الكلام.", transcriptEmpty: "لم يتم التعرف على كلام واضح في التسجيل. حاول التسجيل مجدداً وبصوت واضح.",
    success: "اكتمل استخراج النص. راجعه وصحّح الأخطاء قبل التسميع.",
    privacy: "يُرسل التسجيل مؤقتاً إلى الخادم للتحويل إلى نص، ثم يُحذف الملف المؤقت. يبقى في ذاكرة الصفحة حتى نجاح التقييم الحرفي، ولا يُحفظ في حساب أو سجل دائم.",
    warning: "هذه نتيجة حرفية أولية وليست حكماً نهائياً على الفهم؛ قد تُحسب المرادفات أو إعادة الصياغة اختلافات. راجع النتيجة بنفسك.", requestTimeout: "استغرق الطلب وقتاً أطول من اللازم. حاول مجدداً.", apiNotConfigured: "عنوان خادم E7FAZ غير مضبوط. أضف VITE_API_URL إلى إعدادات البناء.", connectionError: "تعذّر الاتصال بالخادم. تحقق من الإنترنت ومن تشغيل خادم E7FAZ.", noTextDetected: "لم يُعثر على نص واضح في الصورة. جرّب صورة أوضح ومضاءة جيداً.", audioTooLarge: "التسجيل يتجاوز 20 ميغابايت. أعد التسجيل لمدة أقصر.", discardAudio: "حذف التسجيل",
    fileTooLarge: "حجم الصورة يتجاوز 5 ميغابايت. اختر صورة أصغر.", fileTypeError: "نوع الصورة غير مدعوم. استخدم JPEG أو PNG أو WEBP.",
    reevaluate: "إعادة التقييم بعد تصحيح النص", errorsTitle: "تفصيل الأخطاء", critical: "حرج", major: "نقص", review: "يحتاج مراجعة", minor: "إضافي", spelling: "أخطاء إملائية محتملة", semanticTitle: "مؤشر التشابه الدلالي (تجريبي)", semanticUnavailable: "التقييم الدلالي غير متاح حالياً؛ نتيجة المقارنة الحرفية أعلاه ما زالت صالحة.", semanticReview: "توجد اختلافات في الأرقام أو الوحدات أو كلمات النفي أو المصطلحات العلمية المعروفة؛ راجع الدرس الأصلي.", semanticSafe: "لم تُكتشف اختلافات في الأرقام والوحدات والنفي والمصطلحات العلمية المدرجة في قاموس محدود؛ وهذا لا يثبت صحة المعنى.", semanticRecommendation: "توصية المراجعة", semanticCritical: "مراجعة حقيقة أساسية", semanticParaphrase: "احتمال إعادة صياغة", semanticWording: "مراجعة الصياغة", semanticLow: "تشابه منخفض", missingMarkers: "مؤشرات ناقصة", unexpectedMarkers: "مؤشرات إضافية", dimensionNegations: "كلمات النفي", dimensionScience: "المصطلحات العلمية", dimensionNumbers: "الأرقام والوحدات والتواريخ", dimensionMatch: "متطابق", dimensionMismatch: "يوجد اختلاف",
  },
  fr: {
    eyebrow: "Votre assistant de révision", title: "E7FAZ",
    intro: "Photographiez votre leçon, vérifiez le texte, puis enregistrez votre récitation pour obtenir une comparaison préliminaire.",
    diagnosticsTitle: "État des services API", diagnosticRefresh: "Actualiser", diagnosticLoading: "Vérification de la configuration...", diagnosticUnavailable: "État des services indisponible. Vérifiez la connexion au serveur.", diagnosticReady: "Comparaison littérale disponible", diagnosticMissing: "Dépendances manquantes", diagnosticUnverified: "Dépendances détectées ; exécution du modèle non vérifiée", diagnosticOcr: "Extraction du texte (OCR)", diagnosticSpeech: "Transcription audio", diagnosticSemantic: "Analyse sémantique", diagnosticLiteral: "Comparaison littérale", diagnosticNote: "Ce contrôle ne vérifie ni les poids des modèles, ni leur précision, ni leur disponibilité réelle.",
    upload: "1. Image de la leçon", previewLabel: "Aperçu de l’image sélectionnée", language: "Langue de la leçon", choose: "Choisir une image", extract: "Extraire le texte", working: "Extraction...",
    result: "2. Texte de référence — modifiable", empty: "Le texte extrait apparaîtra ici.",
    ready: "Page imprimée nette (JPEG, PNG ou WEBP, 5 Mo maximum).",
    recordingLimitReached: "Enregistrement arrêté automatiquement après deux minutes. Vous pouvez maintenant le transcrire.", start: "Démarrer l'enregistrement", stop: "Arrêter", recording: "Enregistrement...", listen: "Enregistrement prêt",
    practice: "3. Récitation", transcribe: "Transcrire et évaluer", processing: "Analyse audio...",
    score: "Taux de correspondance littérale", scoreNote: "Ce taux mesure uniquement les mots identiques. Il ne prouve ni la compréhension ni l’exactitude du sens. Vérifiez les différences et les termes scientifiques.", matched: "Mots correspondants", missing: "Mots manquants", different: "Différences", inserted: "Mots ajoutés",
    noReference: "Ajoutez d'abord le texte de référence.", micError: "Micro inaccessible. Vérifiez l'autorisation du navigateur et qu’aucune autre application ne l’utilise.", micDenied: "Accès au microphone refusé. Autorisez le microphone dans les paramètres du navigateur.", micUnsupported: "L’enregistrement n’est pas pris en charge par ce navigateur ou ce contexte. Ouvrez le site en HTTPS ou utilisez un navigateur récent.",
    extractError: "Extraction impossible. Vérifiez le serveur et le moteur OCR.",
    languageMismatch: "Attention : la langue détectée dans l’enregistrement diffère de la langue de la leçon. Vérifiez manuellement le texte avant l’évaluation.",
    languageDetectionNote: "La détection automatique peut se tromper, notamment avec un enregistrement court ou peu clair. Vérifiez le texte vous-même.",
    speechError: "Transcription impossible. Vérifiez l'installation du moteur vocal.", transcriptEmpty: "Aucune parole claire n’a été reconnue. Réessayez avec un enregistrement plus audible.",
    success: "Extraction terminée. Vérifiez le texte avant la récitation.",
    privacy: "L’audio est envoyé temporairement au serveur puis le fichier temporaire est supprimé. Il reste en mémoire dans la page jusqu’à la comparaison, sans être enregistré dans un compte ni un historique.",
    warning: "Résultat lexical préliminaire, pas une évaluation complète du sens. Les synonymes et reformulations peuvent être signalés comme différences.", requestTimeout: "Le serveur met trop de temps à répondre. Veuillez réessayer.", apiNotConfigured: "L’adresse du serveur E7FAZ n’est pas configurée. Définissez VITE_API_URL dans les variables de build.", connectionError: "Connexion au serveur impossible. Vérifiez Internet et le démarrage de l’API E7FAZ.", noTextDetected: "Aucun texte lisible détecté. Essayez une image plus nette et mieux éclairée.", audioTooLarge: "L’enregistrement dépasse 20 Mo. Faites un enregistrement plus court.", discardAudio: "Supprimer l’enregistrement",
    fileTooLarge: "L’image dépasse 5 Mo. Choisissez une image plus légère.", fileTypeError: "Format non pris en charge. Utilisez JPEG, PNG ou WEBP.",
    reevaluate: "Réévaluer après correction", errorsTitle: "Détail des erreurs", critical: "Critique", major: "Omission", review: "À vérifier", minor: "Ajout", spelling: "Erreurs orthographiques possibles", semanticTitle: "Similarité sémantique (expérimentale)", semanticUnavailable: "L'analyse sémantique est indisponible. La comparaison lexicale ci-dessus reste valable.", semanticReview: "Des nombres, unités, négations ou termes scientifiques reconnus diffèrent : vérifiez la leçon originale.", semanticSafe: "Aucune différence détectée dans les nombres, unités, négations et termes scientifiques d’un lexique limité ; cela ne garantit pas l’exactitude du sens.", semanticRecommendation: "Recommandation", semanticCritical: "Vérifier un fait critique", semanticParaphrase: "Reformulation possible", semanticWording: "Vérifier la formulation", semanticLow: "Similarité faible", missingMarkers: "Marqueurs manquants", unexpectedMarkers: "Marqueurs supplémentaires", dimensionNegations: "Négations", dimensionScience: "Termes scientifiques", dimensionNumbers: "Nombres, unités et dates", dimensionMatch: "Correspondance", dimensionMismatch: "Différence détectée",
  },
  en: {
    eyebrow: "Your revision assistant", title: "E7FAZ",
    intro: "Photograph your lesson, review the text, then record your recitation for a preliminary comparison.",
    diagnosticsTitle: "API service status", diagnosticRefresh: "Refresh check", diagnosticLoading: "Checking service configuration...", diagnosticUnavailable: "Could not load service status. Check the API connection.", diagnosticReady: "Literal comparison available", diagnosticMissing: "Dependencies missing", diagnosticUnverified: "Dependencies detected; model runtime not verified", diagnosticOcr: "Text extraction (OCR)", diagnosticSpeech: "Speech transcription", diagnosticSemantic: "Semantic review", diagnosticLiteral: "Literal comparison", diagnosticNote: "This check does not verify model weights, accuracy, or actual runtime readiness.",
    upload: "1. Lesson image", previewLabel: "Selected image preview", language: "Lesson language", choose: "Choose lesson image", extract: "Extract text", working: "Extracting...",
    result: "2. Reference text — editable", empty: "Extracted text will appear here.",
    ready: "Choose a clear printed page (JPEG, PNG, or WEBP, up to 5 MB).",
    recordingLimitReached: "Recording stopped automatically after two minutes. You can now transcribe it.", start: "Start recording", stop: "Stop recording", recording: "Recording...", listen: "Recording ready",
    practice: "3. Recitation", transcribe: "Transcribe and evaluate", processing: "Analysing audio...",
    score: "Literal word match rate", scoreNote: "This rate measures exact word matches only. It does not prove understanding or factual correctness. Review differences and scientific terms.", matched: "Matched words", missing: "Missing words", different: "Differences", inserted: "Extra words",
    noReference: "Add the reference text first.", micError: "Microphone unavailable. Check browser permission and make sure another app is not using it.", micDenied: "Microphone permission was denied. Allow microphone access in your browser settings.", micUnsupported: "Recording is not supported by this browser or context. Open the site over HTTPS or use a modern browser.",
    extractError: "Text extraction failed. Check the API server and OCR engine.",
    languageMismatch: "Warning: the language detected in the recording differs from the selected lesson language. Review the transcript manually before evaluation.",
    languageDetectionNote: "Automatic language detection can be wrong, especially with short or unclear recordings. Review the transcript yourself.",
    speechError: "Transcription failed. Check speech engine installation.", transcriptEmpty: "No clear speech was recognized. Please record again in a quieter environment.",
    success: "Text extracted. Review and correct it before reciting.",
    privacy: "Audio is sent temporarily to the server and the temporary file is deleted after processing. It remains in page memory until the comparison succeeds and is not saved to an account or history.",
    warning: "This is a preliminary literal comparison, not a full meaning assessment. Synonyms and paraphrases may be flagged as differences.", requestTimeout: "The server took too long to respond. Please try again.", apiNotConfigured: "The E7FAZ server URL is not configured. Set VITE_API_URL in the build environment.", connectionError: "Could not connect to the server. Check your internet connection and E7FAZ API availability.", noTextDetected: "No readable text was found. Try a clearer, well-lit image.", audioTooLarge: "The recording exceeds 20 MB. Please make a shorter recording.", discardAudio: "Discard recording",
    fileTooLarge: "The image exceeds 5 MB. Choose a smaller image.", fileTypeError: "Unsupported image type. Use JPEG, PNG, or WEBP.",
    reevaluate: "Re-evaluate after editing", errorsTitle: "Error breakdown", critical: "Critical", major: "Omission", review: "Review", minor: "Extra", spelling: "Possible spelling slips", semanticTitle: "Semantic similarity (experimental)", semanticUnavailable: "Semantic analysis is currently unavailable. The literal comparison above is still available.", semanticReview: "Numbers, units, negations, or recognized scientific terms differ. Check the original lesson.", semanticSafe: "No differences were detected in numbers, units, negations, or selected terms from a limited science vocabulary; this does not prove semantic correctness.", semanticRecommendation: "Review recommendation", semanticCritical: "Check a critical fact", semanticParaphrase: "Possible paraphrase", semanticWording: "Review wording", semanticLow: "Low similarity", missingMarkers: "Missing markers", unexpectedMarkers: "Unexpected markers", dimensionNegations: "Negations", dimensionScience: "Scientific terms", dimensionNumbers: "Numbers, units and dates", dimensionMatch: "Matched", dimensionMismatch: "Difference detected",
  },
};

export default function App() {
  const [language, setLanguage] = useState<Language>("ar");
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [ocrConfidence, setOcrConfidence] = useState<number | null>(null);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const [transcript, setTranscript] = useState("");
  const [detectedLanguage, setDetectedLanguage] = useState<Language | null>(null);
  const [detectedLanguageProbability, setDetectedLanguageProbability] = useState<number | null>(null);
  const [semantic, setSemantic] = useState<SemanticResult | null>(null);
  const [semanticUnavailable, setSemanticUnavailable] = useState(false);
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [capabilityState, setCapabilityState] = useState<"loading" | "ready" | "unavailable">("loading");
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const recordingLimitTimerRef = useRef<number | null>(null);
  const mountedRef = useRef(true);
  const t = copy[language];
  const rtl = language === "ar";

  useEffect(() => {
    document.documentElement.lang = language;
    document.documentElement.dir = rtl ? "rtl" : "ltr";
  }, [language, rtl]);


  useEffect(() => {
    if (!file) { setPreviewUrl(null); return; }
    const objectUrl = URL.createObjectURL(file);
    setPreviewUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      const recorder = recorderRef.current;
      if (recorder && recorder.state !== "inactive") {
        try { recorder.stop(); } catch { /* The recorder may already be stopping. */ }
      }
      if (recordingLimitTimerRef.current !== null) window.clearTimeout(recordingLimitTimerRef.current);
      recordingLimitTimerRef.current = null;
      recorder?.stream.getTracks().forEach(track => track.stop());
      recorderRef.current = null;
      chunksRef.current = [];
    };
  }, []);

  async function refreshCapabilities() {
    if (!API_URL) { setCapabilities(null); setCapabilityState("unavailable"); return; }
    setCapabilityState("loading");
    try {
      const response = await fetchWithTimeout(`${API_URL}/api/v1/status/capabilities`, {}, 8_000);
      if (!response.ok) throw new Error("status-unavailable");
      const payload = await response.json();
      if (!payload?.ok || !payload?.capabilities) throw new Error("status-invalid");
      if (mountedRef.current) { setCapabilities(payload.capabilities as Capabilities); setCapabilityState("ready"); }
    } catch {
      if (mountedRef.current) setCapabilityState("unavailable");
    }
  }

  useEffect(() => { void refreshCapabilities(); }, []);

  function requireApiUrl() {
    if (!API_URL) throw new Error(t.apiNotConfigured);
  }

  async function extractText() {
    if (!file) return;
    setBusy(true); setStatus(""); setEvaluation(null); setTranscript(""); setDetectedLanguage(null); setDetectedLanguageProbability(null); setAudioBlob(null); setSemantic(null); setSemanticUnavailable(false);
    const form = new FormData(); form.append("file", file); form.append("language", language);
    try {
      requireApiUrl();
      const response = await fetchWithTimeout(`${API_URL}/api/v1/ocr/extract`, { method: "POST", body: form }, 180_000);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(response.status === 503 ? t.extractError : typeof payload.detail === "string" ? payload.detail : t.extractError);
      const ocrResult = payload.result as OCRResult;
      if (!ocrResult.text?.trim()) throw new Error(t.noTextDetected);
      setText(ocrResult.text); setOcrConfidence(ocrResult.confidence); setStatus(t.success);
    } catch (error) { setStatus(error instanceof TypeError ? t.connectionError : isRequestTimeout(error) ? t.requestTimeout : error instanceof Error ? error.message : t.extractError); }
    finally { setBusy(false); }
  }

  async function startRecording() {
    let activeStream: MediaStream | null = null;
    try {
      const localDevelopmentHost = ["localhost", "127.0.0.1", "::1"].includes(window.location.hostname);
      if (!window.isSecureContext && !localDevelopmentHost) throw new Error("insecure-context");
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error("unsupported");
      activeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mountedRef.current) {
        activeStream.getTracks().forEach(track => track.stop());
        return;
      }
      const stream = activeStream;
      const preferred = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/mp4"].find(type => MediaRecorder.isTypeSupported(type));
      const recorder = preferred ? new MediaRecorder(stream, { mimeType: preferred }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = event => { if (event.data.size > 0) chunksRef.current.push(event.data); };
      recorder.onstop = () => {
        if (recordingLimitTimerRef.current !== null) window.clearTimeout(recordingLimitTimerRef.current);
        recordingLimitTimerRef.current = null;
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        chunksRef.current = [];
        stream.getTracks().forEach(track => track.stop());
        recorderRef.current = null;
        if (!mountedRef.current) return;
        setRecording(false);
        if (blob.size > 20 * 1024 * 1024) { setAudioBlob(null); setStatus(t.audioTooLarge); return; }
        setAudioBlob(blob);
      };
      recorder.onerror = () => {
        if (recordingLimitTimerRef.current !== null) window.clearTimeout(recordingLimitTimerRef.current);
        recordingLimitTimerRef.current = null;
        chunksRef.current = [];
        stream.getTracks().forEach(track => track.stop());
        recorderRef.current = null;
        chunksRef.current = [];
        if (!mountedRef.current) return;
        setAudioBlob(null); setRecording(false); setStatus(t.micError);
      };
      recorderRef.current = recorder; recorder.start();
      recordingLimitTimerRef.current = window.setTimeout(() => {
        if (recorder.state !== "inactive") {
          try { recorder.stop(); setStatus(t.recordingLimitReached); }
          catch { setStatus(t.micError); }
        }
      }, 120_000);
      setAudioBlob(null); setEvaluation(null); setTranscript(""); setDetectedLanguage(null); setDetectedLanguageProbability(null); setSemantic(null); setSemanticUnavailable(false); setRecording(true); setStatus("");
    } catch (error) {
      activeStream?.getTracks().forEach(track => track.stop());
      chunksRef.current = [];
      recorderRef.current = null;
      if (!mountedRef.current) return;
      const errorName = error instanceof DOMException ? error.name : "";
      const message = error instanceof Error ? error.message : "";
      const statusMessage = message === "unsupported" || message === "insecure-context"
        ? t.micUnsupported
        : errorName === "NotAllowedError" || errorName === "SecurityError"
          ? t.micDenied
          : t.micError;
      setRecording(false); setStatus(statusMessage);
    }
  }

  function stopRecording() {
    if (recordingLimitTimerRef.current !== null) window.clearTimeout(recordingLimitTimerRef.current);
    recordingLimitTimerRef.current = null;
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      try {
        recorder.stop();
      } catch {
        recorder.stream.getTracks().forEach(track => track.stop());
        recorderRef.current = null;
        chunksRef.current = [];
        setAudioBlob(null);
        setRecording(false);
        setStatus(t.micError);
      }
    }
  }

  async function transcribeAndEvaluate() {
    if (!audioBlob) return;
    if (!text.trim()) { setStatus(t.noReference); return; }
    setBusy(true); setStatus(""); setEvaluation(null); setTranscript(""); setDetectedLanguage(null); setDetectedLanguageProbability(null); setSemantic(null); setSemanticUnavailable(false);
    try {
      requireApiUrl();
      const extension = audioBlob.type.includes("ogg") ? "ogg" : audioBlob.type.includes("mp4") ? "m4a" : "webm";
      const audioFile = new File([audioBlob], `recitation.${extension}`, { type: audioBlob.type || "audio/webm" });
      const form = new FormData(); form.append("file", audioFile); form.append("language", language);
      const response = await fetchWithTimeout(`${API_URL}/api/v1/speech/transcribe`, { method: "POST", body: form }, 180_000);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(response.status === 503 ? t.speechError : typeof payload.detail === "string" ? payload.detail : t.speechError);
      const recognizedText = String(payload.result?.text ?? "").trim();
      if (!recognizedText) throw new Error(t.transcriptEmpty);
      const detected = payload.result?.detected_language;
      const rawProbability = payload.result?.detected_language_probability;
      const probability = typeof rawProbability === "number" && Number.isFinite(rawProbability) &&
        rawProbability >= 0 && rawProbability <= 1 ? rawProbability : null;
      setDetectedLanguage(detected === "ar" || detected === "fr" || detected === "en" ? detected : null);
      setDetectedLanguageProbability(probability);
      setTranscript(recognizedText);
      const resultResponse = await fetchWithTimeout(`${API_URL}/api/v1/practice/evaluate`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reference_text: text, transcript: recognizedText }),
      }, 45_000);
      const resultPayload = await resultResponse.json().catch(() => ({}));
      if (!resultResponse.ok) throw new Error(typeof resultPayload.detail === "string" ? resultPayload.detail : t.speechError);
      setEvaluation(resultPayload.result as Evaluation);
      setAudioBlob(null);
      try {
        const semanticResponse = await fetchWithTimeout(`${API_URL}/api/v1/practice/semantic-check`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reference_text: text, transcript: recognizedText, language }),
        }, 45_000);
        const semanticPayload = await semanticResponse.json().catch(() => ({}));
        if (!semanticResponse.ok) throw new Error("semantic-unavailable");
        setSemantic(semanticPayload.result as SemanticResult);
      } catch { setSemanticUnavailable(true); }
    } catch (error) { setStatus(error instanceof TypeError ? t.connectionError : isRequestTimeout(error) ? t.requestTimeout : error instanceof Error ? error.message : t.speechError); }
    finally { setBusy(false); }
  }

  async function reevaluateTranscript() {
    if (!text.trim() || !transcript.trim()) return;
    setBusy(true);
    setStatus("");
    setEvaluation(null);
    setSemantic(null);
    setSemanticUnavailable(false);
    try {
      requireApiUrl();
      const response = await fetchWithTimeout(`${API_URL}/api/v1/practice/evaluate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reference_text: text, transcript }),
      }, 45_000);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : t.speechError);
      setEvaluation(payload.result as Evaluation);
      try {
        const semanticResponse = await fetchWithTimeout(`${API_URL}/api/v1/practice/semantic-check`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reference_text: text, transcript, language }),
        }, 45_000);
        const semanticPayload = await semanticResponse.json().catch(() => ({}));
        if (!semanticResponse.ok) throw new Error("semantic-unavailable");
        setSemantic(semanticPayload.result as SemanticResult);
      } catch {
        setSemanticUnavailable(true);
      }
    } catch (error) {
      setStatus(error instanceof TypeError ? t.connectionError : isRequestTimeout(error) ? t.requestTimeout : error instanceof Error ? error.message : t.speechError);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page" dir={rtl ? "rtl" : "ltr"}>
      <section className="workspace">
        <header className="topbar">
          <div className="brand">احفظ <span>| E7FAZ</span></div>
          <label className="language-picker"><span>{t.language}</span>
            <select disabled={busy || recording} value={language} onChange={event => { setLanguage(event.target.value as Language); setText(""); setOcrConfidence(null); setStatus(""); setEvaluation(null); setTranscript(""); setDetectedLanguage(null); setDetectedLanguageProbability(null); setAudioBlob(null); setSemantic(null); setSemanticUnavailable(false); }}>
              <option value="ar">العربية</option><option value="fr">Français</option><option value="en">English</option>
            </select>
          </label>
        </header>
        <section className="hero"><p className="eyebrow">{t.eyebrow}</p><h1>{t.title}</h1><p className="intro">{t.intro}</p></section>
        <section className="diagnostics" aria-live="polite">
          <div className="diagnostics-heading"><h2>{t.diagnosticsTitle}</h2><button type="button" className="diagnostic-refresh" disabled={capabilityState === "loading"} onClick={() => void refreshCapabilities()}>{t.diagnosticRefresh}</button></div>
          {capabilityState === "loading" && <p className="hint">{t.diagnosticLoading}</p>}
          {capabilityState === "unavailable" && <p className="hint">{t.diagnosticUnavailable}</p>}
          {capabilities && <div className="diagnostic-grid">
            {([["literal_evaluation", t.diagnosticLiteral], ["ocr", t.diagnosticOcr], ["speech", t.diagnosticSpeech], ["semantic_review", t.diagnosticSemantic]] as const).map(([key, label]) => {
              const item = capabilities[key];
              const message = item.runtime_tested ? t.diagnosticReady : item.dependencies_detected ? t.diagnosticUnverified : t.diagnosticMissing;
              const state = item.runtime_tested ? "verified" : item.dependencies_detected ? "unverified" : "missing";
              return <div className="diagnostic-item" key={key}><strong>{label}</strong><span className={`diagnostic-state ${state}`}>{message}</span></div>;
            })}
          </div>}
          {capabilities && <p className="hint diagnostic-note">{t.diagnosticNote}</p>}
        </section>
        <section className="panel">
          <h2>{t.upload}</h2>
          <input type="file" disabled={busy || recording} accept="image/jpeg,image/png,image/webp" aria-label={t.choose} onChange={event => {
            const selected = event.target.files?.[0] ?? null;
            setText(""); setOcrConfidence(null); setEvaluation(null); setTranscript(""); setDetectedLanguage(null); setDetectedLanguageProbability(null); setAudioBlob(null); setSemantic(null); setSemanticUnavailable(false);
            if (selected && selected.size > 5 * 1024 * 1024) { setFile(null); setStatus(t.fileTooLarge); event.target.value = ""; return; }
            if (selected && !["image/jpeg", "image/png", "image/webp"].includes(selected.type)) { setFile(null); setStatus(t.fileTypeError); event.target.value = ""; return; }
            setFile(selected); setStatus("");
          }} />
          <p className="hint">{t.ready}</p>
          {file && <p className="file-name">{file.name} · {(file.size / 1024 / 1024).toFixed(2)} MB</p>}
          {previewUrl && <figure className="lesson-preview"><figcaption>{t.previewLabel}</figcaption><img src={previewUrl} alt={t.previewLabel} /></figure>}
          <button type="button" disabled={!file || busy} onClick={extractText}>{busy ? t.working : t.extract}</button>
        </section>
        <section className="panel">
          <h2>{t.result}</h2>
          <textarea disabled={busy || recording} value={text} onChange={event => { setText(event.target.value); setEvaluation(null); setSemantic(null); setSemanticUnavailable(false); }} placeholder={t.empty} rows={10} spellCheck />
          {ocrConfidence !== null && <p className="ocr-confidence" role="status">
            {language === "ar" ? "مؤشر ثقة محرك OCR: " : language === "fr" ? "Indice de confiance OCR : " : "OCR engine confidence: "}
            <strong>{Math.round(ocrConfidence * 100)}%</strong>
            <span>{language === "ar" ? " — مؤشر تقني تقريبي وليس ضماناً لصحة النص." : language === "fr" ? " — indication technique, sans garantie d'exactitude." : " — a technical estimate, not a guarantee of text accuracy."}</span>
          </p>}
          <p className="hint">{language === "ar" ? "تأكد من صحة النص قبل بدء التدريب." : language === "fr" ? "Vérifiez le texte avant de commencer." : "Check the text before practice."}</p>
        </section>
        <section className="panel">
          <h2>{t.practice}</h2>
          <div className="record-controls">
            {!recording
              ? <button type="button" className="secondary-button" disabled={busy || !text.trim()} onClick={startRecording}>{t.start}</button>
              : <button type="button" className="stop-button" onClick={stopRecording}>{t.stop}</button>}
            {recording && <span className="recording-indicator" role="status">{t.recording}</span>}
            {audioBlob && !recording && <><span className="hint">{t.listen} · {(audioBlob.size / 1024).toFixed(0)} KB</span><button type="button" className="secondary-button" disabled={busy} onClick={() => { setAudioBlob(null); chunksRef.current = []; setTranscript(""); setDetectedLanguage(null); setDetectedLanguageProbability(null); setEvaluation(null); setSemantic(null); setSemanticUnavailable(false); setStatus(""); }}>{t.discardAudio}</button></>}
          </div>
          <button type="button" disabled={!audioBlob || recording || busy} onClick={transcribeAndEvaluate}>{busy ? t.processing : t.transcribe}</button>
          <p className="hint">{t.privacy}</p>
          {transcript && <div className="transcript-editor">
            <label className="transcript-label" htmlFor="recognized-transcript">{language === "ar" ? "النص الذي تعرّف عليه النظام — راجعه" : language === "fr" ? "Texte reconnu — vérifiez-le" : "Recognized transcript — review it"}</label>
            <p className="hint">{t.languageDetectionNote}</p>
            {detectedLanguage && detectedLanguage !== language && detectedLanguageProbability !== null && detectedLanguageProbability >= 0.6 && <p className="status" role="alert">{t.languageMismatch} ({language === "ar" ? "العربية" : language === "fr" ? "Français" : "English"} ← {detectedLanguage === "ar" ? "العربية" : detectedLanguage === "fr" ? "Français" : "English"})</p>}
            <textarea id="recognized-transcript" className="transcript-box" disabled={busy} value={transcript} onChange={event => { setTranscript(event.target.value); setEvaluation(null); setSemantic(null); setSemanticUnavailable(false); }} rows={5} />
            <button type="button" className="secondary-button" disabled={busy || !transcript.trim()} onClick={reevaluateTranscript}>{t.reevaluate}</button>
          </div>}
          {evaluation && <div className="evaluation" aria-live="polite">
            <div className="score"><strong>{evaluation.score}%</strong><span>{t.score}</span></div>
            <p className="score-note">{t.scoreNote}</p>
            <div className="result-grid">
              <div><strong>{evaluation.matched.length}</strong><span>{t.matched}</span></div>
              <div><strong>{evaluation.missing.length}</strong><span>{t.missing}</span></div>
              <div><strong>{evaluation.different.length}</strong><span>{t.different}</span></div>
              <div><strong>{evaluation.inserted.length}</strong><span>{t.inserted}</span></div>
            </div>
            {evaluation.missing.length > 0 && <p><b>{t.missing}:</b> {evaluation.missing.join("، ")}</p>}
            {evaluation.different.length > 0 && <p><b>{t.different}:</b> {evaluation.different.map(item => `${item.expected} ← ${item.spoken}`).join(" · ")}</p>}
            {evaluation.inserted.length > 0 && <p><b>{t.inserted}:</b> {evaluation.inserted.join("، ")}</p>}
            {evaluation.error_summary && <div className="error-summary" aria-label={t.errorsTitle}>
              <h3>{t.errorsTitle}</h3>
              <div className="error-counts">
                <span><strong>{evaluation.error_summary.critical}</strong> {t.critical}</span>
                <span><strong>{evaluation.error_summary.major}</strong> {t.major}</span>
                <span><strong>{evaluation.error_summary.review}</strong> {t.review}</span>
                <span><strong>{evaluation.error_summary.minor}</strong> {t.minor}</span>
                <span><strong>{evaluation.spelling_review_count ?? 0}</strong> {t.spelling}</span>
              </div>
              {evaluation.error_categories && evaluation.error_categories.length > 0 && <ul className="error-list">
                {evaluation.error_categories.map((item, index) => <li key={item.type + "-" + index} className={"severity-" + item.severity}>
                  <strong>{item.expected && item.spoken ? item.expected + " ← " + item.spoken : item.expected || item.spoken}</strong>
                  <span>{item.explanation}</span>
                </li>)}
              </ul>}
            </div>}
            <p className="hint">{t.warning}</p>
            {(semantic || semanticUnavailable) && <div className="semantic-result">
              <h3>{t.semanticTitle}</h3>
              {semanticUnavailable && <p className="hint">{t.semanticUnavailable}</p>}
              {semantic && <>
                <strong>{Math.round(semantic.similarity * 100)}%</strong>
                <p>{semantic.critical_markers_match ? t.semanticSafe : t.semanticReview}</p>
                <p><strong>{t.semanticRecommendation}: </strong>{
                  semantic.review_recommendation === "critical_fact_review" ? t.semanticCritical :
                  semantic.review_recommendation === "possible_paraphrase_review" ? t.semanticParaphrase :
                  semantic.review_recommendation === "wording_review" ? t.semanticWording : t.semanticLow
                }</p>
                <p>{semantic.review_explanation}</p>
                {semantic.review_dimensions?.length > 0 && <div className="review-dimensions">
                  {semantic.review_dimensions.map(item => {
                    const label = item.dimension === "negations" ? t.dimensionNegations :
                      item.dimension === "scientific_terms" ? t.dimensionScience : t.dimensionNumbers;
                    return <section className="review-dimension" key={item.dimension}>
                      <strong>{label}</strong>
                      <span className={item.matches ? "dimension-match" : "dimension-mismatch"}>{item.matches ? t.dimensionMatch : t.dimensionMismatch}</span>
                      {item.missing.length > 0 && <p><b>{t.missingMarkers}:</b> {item.missing.join(" · ")}</p>}
                      {item.unexpected.length > 0 && <p><b>{t.unexpectedMarkers}:</b> {item.unexpected.join(" · ")}</p>}
                    </section>;
                  })}
                </div>}
                {semantic.missing_critical_markers.length > 0 && <p><b>{t.missingMarkers}:</b> {semantic.missing_critical_markers.join(" · ")}</p>}
                {semantic.unexpected_critical_markers.length > 0 && <p><b>{t.unexpectedMarkers}:</b> {semantic.unexpected_critical_markers.join(" · ")}</p>}
                <p className="hint">{semantic.notice}</p>
              </>}
            </div>}
          </div>}
        </section>
        {status && <p className="status" role="status">{status}</p>}
        <footer>العربية · Français · English</footer>
      </section>
    </main>
  );
}

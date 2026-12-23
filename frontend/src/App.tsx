export default function App() {
  return (
    <main className="page" dir="rtl">
      <section className="hero">
        <p className="eyebrow">مساعدك الذكي للمراجعة</p>
        <h1>احفظ <span>| E7FAZ</span></h1>
        <p className="intro">
          تدرّب على استرجاع دروسك بصوتك، واحصل على ملاحظات تساعدك على معرفة
          ما تذكّرته وما يحتاج إلى مراجعة.
        </p>
        <div className="notice">
          النسخة الأولية قيد التطوير. رفع الصور والتسجيل والتقييم لم تُفعّل بعد.
        </div>
        <button type="button" disabled>ابدأ جلسة مراجعة — قريباً</button>
        <p className="languages">العربية · Français · English</p>
      </section>
    </main>
  );
}
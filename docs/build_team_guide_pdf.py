"""Generate a comprehensive Turkish Team Study & Presentation Guide PDF for INF444 MAPF."""

from __future__ import annotations

from pathlib import Path
import weasyprint

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "docs" / "INF444_MAPF_Ekip_Rehberi.pdf"

IMG_UI_CBS = (ROOT / "report" / "figures" / "ui_warehouse_cbs.png").as_uri()
IMG_UI_GRAPH_FULL = (ROOT / "report" / "figures" / "ui_cbs_graph_full.png").as_uri()
IMG_UI_CA_TREE = (ROOT / "experiments" / "plots" / "ui_ca_tree_fr.png").as_uri()
IMG_UI_TRAP_SPINE = (ROOT / "experiments" / "plots" / "ui_trap_spine_fr.png").as_uri()

IMG_FIG1 = (ROOT / "report" / "figures" / "fig1_scaling_time_success.png").as_uri()
IMG_FIG2 = (ROOT / "report" / "figures" / "fig2_states_memory.png").as_uri()
IMG_FIG3 = (ROOT / "report" / "figures" / "fig3_quality_soc_makespan.png").as_uri()
IMG_FIG4 = (ROOT / "report" / "figures" / "fig4_heuristic_ablation.png").as_uri()

HTML = r"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<title>INF444 MAPF — Kapsamlı Ekip Çalışma ve Sunum Rehberi</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @top-left {{
      content: "INF444 — Multi-Agent Pathfinding (MAPF) | Ekip Çalışma & Sunum Rehberi";
      font-family: "DejaVu Sans", sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
    @bottom-left {{
      content: "Université Galatasaray — Département de Génie Informatique";
      font-family: "DejaVu Sans", sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
    @bottom-right {{
      content: "Sayfa " counter(page) " / " counter(pages);
      font-family: "DejaVu Sans", sans-serif;
      font-size: 8pt;
      font-weight: bold;
      color: #334155;
    }}
  }}
  @page :first {{
    margin: 0;
    @top-left {{ content: none; }}
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: "DejaVu Sans", "Liberation Sans", sans-serif;
    font-size: 9.4pt;
    line-height: 1.5;
    color: #1e293b;
    margin: 0;
    padding: 0;
  }}

  /* Cover Page */
  .cover {{
    width: 210mm;
    height: 297mm;
    background: linear-gradient(155deg, #0f172a 0%, #1e293b 55%, #1d4ed8 100%);
    color: #f8fafc;
    padding: 26mm 20mm 22mm 20mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
  }}
  .cover-badge {{
    display: inline-block;
    background: rgba(59, 130, 246, 0.25);
    border: 1px solid #60a5fa;
    color: #bfdbfe;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 9pt;
    font-weight: bold;
    letter-spacing: 0.6px;
    margin-bottom: 14px;
  }}
  .cover h1 {{
    font-size: 28pt;
    line-height: 1.18;
    margin: 0 0 12px 0;
    color: #ffffff;
  }}
  .cover-sub {{
    font-size: 12.5pt;
    color: #cbd5e1;
    margin: 0 0 24px 0;
    line-height: 1.45;
  }}
  .cover-box {{
    background: rgba(15, 23, 42, 0.68);
    border: 1px solid rgba(148, 163, 184, 0.35);
    border-radius: 10px;
    padding: 16px 18px;
    margin-top: 10px;
  }}
  .cover-box h3 {{
    margin: 0 0 8px 0;
    color: #fbbf24;
    font-size: 10.5pt;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }}
  .cover-grid {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .member-pill {{
    background: rgba(30, 41, 59, 0.9);
    border: 1px solid rgba(96, 165, 250, 0.4);
    border-radius: 8px;
    padding: 8px 12px;
    width: 48%;
    font-size: 9.5pt;
  }}
  .member-pill strong {{ color: #ffffff; display: block; }}
  .member-pill span {{ color: #93c5fd; font-size: 8.5pt; }}
  .cover-toc {{
    margin-top: 16px;
    background: rgba(15, 23, 42, 0.55);
    border-left: 4px solid #38bdf8;
    padding: 12px 16px;
    border-radius: 0 8px 8px 0;
    font-size: 9pt;
    color: #e2e8f0;
  }}
  .cover-toc ol {{ margin: 6px 0 0 18px; padding: 0; }}
  .cover-toc li {{ margin-bottom: 3px; }}
  .cover-footer {{
    border-top: 1px solid rgba(148, 163, 184, 0.35);
    padding-top: 10px;
    font-size: 8.8pt;
    color: #cbd5e1;
    display: flex;
    justify-content: space-between;
  }}

  /* Headings */
  h2 {{
    font-size: 14.5pt;
    color: #0f172a;
    border-bottom: 2.5px solid #2563eb;
    padding-bottom: 4px;
    margin: 18px 0 10px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 11pt;
    color: #1d4ed8;
    margin: 13px 0 6px 0;
    page-break-after: avoid;
  }}
  h4 {{
    font-size: 9.8pt;
    color: #0f172a;
    margin: 9px 0 4px 0;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 7px 0; text-align: justify; }}
  ul, ol {{ margin: 4px 0 9px 18px; padding: 0; }}
  li {{ margin-bottom: 3.5px; }}

  /* Callout boxes */
  .box {{
    border-radius: 7px;
    padding: 10px 13px;
    margin: 9px 0;
    break-inside: avoid;
  }}
  .box-blue {{
    background: #eff6ff;
    border-left: 4px solid #2563eb;
  }}
  .box-amber {{
    background: #fffbeb;
    border-left: 4px solid #d97706;
  }}
  .box-green {{
    background: #f0fdf4;
    border-left: 4px solid #16a34a;
  }}
  .box-red {{
    background: #fef2f2;
    border-left: 4px solid #dc2626;
  }}
  .box-title {{
    font-weight: bold;
    font-size: 9.5pt;
    margin-bottom: 4px;
    color: #0f172a;
  }}

  /* Code / Formulas */
  code {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 8.4pt;
    background: #f1f5f9;
    color: #0f172a;
    padding: 1px 4px;
    border-radius: 3px;
  }}
  pre {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 7.7pt;
    line-height: 1.38;
    background: #0f172a;
    color: #e2e8f0;
    padding: 10px 12px;
    border-radius: 7px;
    overflow-x: hidden;
    white-space: pre-wrap;
    margin: 8px 0;
    break-inside: avoid;
  }}
  .formula {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 12px;
    margin: 7px 0;
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 8.8pt;
    color: #0f172a;
    text-align: center;
    break-inside: avoid;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 7px 0 10px 0;
    font-size: 8.2pt;
    break-inside: auto;
  }}
  tr {{ break-inside: avoid; }}
  th {{
    background: #1e293b;
    color: #ffffff;
    text-align: left;
    padding: 5px 6.5px;
    font-weight: bold;
  }}
  td {{
    border-bottom: 1px solid #cbd5e1;
    padding: 4.2px 6.5px;
    vertical-align: top;
  }}
  tr:nth-child(even) td {{
    background: #f8fafc;
  }}
  .num {{ text-align: right; font-family: "DejaVu Sans Mono", monospace; }}
  .center {{ text-align: center; }}
  .bad {{ color: #dc2626; font-weight: bold; }}
  .good {{ color: #15803d; font-weight: bold; }}

  /* Figures */
  .fig {{
    margin: 10px 0 12px 0;
    text-align: center;
    break-inside: avoid;
  }}
  .fig img {{
    width: 100%;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
  }}
  .fig-caption {{
    font-size: 8.2pt;
    color: #475569;
    margin-top: 5px;
    text-align: left;
  }}

  /* Q&A cards */
  .qa-card {{
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 9px;
    margin-bottom: 4.5px;
    background: #ffffff;
    break-inside: avoid;
  }}
  .qa-q {{
    font-weight: bold;
    color: #1d4ed8;
    margin-bottom: 2px;
    font-size: 8.5pt;
    line-height: 1.3;
  }}
  .qa-a {{
    margin: 0;
    font-size: 8.1pt;
    line-height: 1.34;
  }}
  .qa-fr {{
    margin-top: 2px;
    padding-top: 2px;
    border-top: 1px dashed #cbd5e1;
    font-style: italic;
    color: #334155;
    font-size: 7.7pt;
    line-height: 1.3;
  }}

  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<!-- ==================== COVER PAGE ==================== -->
<div class="cover">
  <div>
    <div class="cover-badge">INF444 — INTELLIGENCE ARTIFICIELLE • EKİP REHBERİ</div>
    <h1>Multi-Agent Pathfinding (MAPF)</h1>
    <p class="cover-sub">
      Projenin Baştan Sona Eksiksiz Anlatımı: Kavramlar Sözlüğü, Matematiksel Formülasyon,
      Space-Time A*, Cooperative A* ve CBS Algoritmaları, Pygame Arayüzü, Test &amp; Benchmark
      Metodolojisi ve 4 Kişilik Sunum Hazırlık Kılavuzu
    </p>

    <div class="cover-box">
      <h3>Proje Ekibi (Université Galatasaray — Bilgisayar Mühendisliği)</h3>
      <div class="cover-grid">
        <div class="member-pill"><strong>Ali Fındıkoğlu</strong><span>22401023</span></div>
        <div class="member-pill"><strong>Kendal Tüzün</strong><span>22401024</span></div>
        <div class="member-pill"><strong>Ziya Hatipoğlu</strong><span>22401976</span></div>
        <div class="member-pill"><strong>Furkan Arda Karaman</strong><span>22401981</span></div>
      </div>
    </div>

    <div class="cover-toc">
      <strong>Bu Rehberde Neler Var?</strong>
      <ol>
        <li>Proje Özeti &amp; 100 Puanlık Değerlendirme Kriterleri Haritası</li>
        <li>Eksiksiz Terimler ve Kavramlar Sözlüğü (18 Temel Terim)</li>
        <li>Matematiksel Formülasyon ve Basitleştirme (35 Puanlık Kısım)</li>
        <li>Algoritmaların Çalışma Mantığı: Space-Time A*, Heuristikler, Cooperative A* ve CBS (CAT &amp; Budama)</li>
        <li>Somut Örnek: 8 Düğümlük Tam CT Ağacı İzlemesi + Görsel Graf</li>
        <li>Python Kod Mimarisi ve Dosya Haritası</li>
        <li>Pygame İnteraktif Arayüz Tasarımı ve Kullanım Kılavuzu</li>
        <li>Doğrulama Testleri (pytest), Benchmark Metodolojisi ve Tüm Grafiklerin Detaylı Yorumu</li>
        <li>10–12 Dakikalık 4 Kişilik Fransızca Sunum Planı + Hocanın Sorabileceği 10 Zor Soru &amp; Hazır Cevaplar</li>
      </ol>
    </div>
  </div>

  <div class="cover-footer">
    <span>Teknoloji: Saf Python 3 + Pygame + NumPy / Matplotlib / Pandas + IEEE LaTeX</span>
    <span>Teslim: 5 Sayfa Fransızca Rapor + 10–12 Dk Sunum</span>
  </div>
</div>

<!-- ==================== SECTION 1 ==================== -->
<h2>1. Proje Özeti ve Yönerge Puanlama Haritası</h2>

<p>
  Bu proje, Galatasaray Üniversitesi Bilgisayar Mühendisliği <strong>INF444 — Intelligence Artificielle</strong> dersi kapsamında
  <strong>Multi-Agent Pathfinding (MAPF)</strong> problemini bir yapay zekâ araştırmacısı bakış açısıyla incelemektedir.
  Hocanın yönergesi açıkça şunu vurgular: <em>“Sadece hazır bir algoritmayı kodlamak yetmez; problemi matematiksel olarak
  modellemeli, uygun soyutlamalar yapmalı, algoritmaların iç işleyişini görselleştirmeli ve sınırlarını deneysel olarak analiz etmelisiniz.”</em>
</p>

<table>
  <thead>
    <tr>
      <th>Değerlendirme Kriteri (Yönerge)</th>
      <th class="center">Puan</th>
      <th>Bizim Projedeki Karşılığı</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>1. Problemi Anlama ve Analiz</strong></td>
      <td class="center"><strong>15</strong></td>
      <td>MAPF'in amacı, girdi/çıktıları, NP-zor (Yu &amp; LaValle 2013) kanıtı, |V|<sup>k</sup> durum patlaması ve deadlock analizi.</td>
    </tr>
    <tr>
      <td><strong>2. Formülasyon ve Soyutlama</strong></td>
      <td class="center"><strong>20</strong></td>
      <td>Graf G=(V,E), 5 eylem (WAIT), birleşik durum S<sub>t</sub>, Stay-at-Target, Vertex &amp; Edge denklemleri, SoC &amp; Makespan + Basitleştirme Tablosu.</td>
    </tr>
    <tr>
      <td><strong>3. Yapay Zekâ Tekniklerinin Seçimi</strong></td>
      <td class="center"><strong>15</strong></td>
      <td>İki tamamlayıcı teknik sıfırdan kodlandı: <strong>Cooperative A*</strong> (hızlı/ayrıştırılmış) vs <strong>CBS</strong> (optimal/tam) + <strong>True-Distance (BFS)</strong> + <strong>CAT</strong>.</td>
    </tr>
    <tr>
      <td><strong>4. Uygulama ve Doğruluk</strong></td>
      <td class="center"><strong>15</strong></td>
      <td>Saf Python (<code>heapq</code>) ile modüler kod, bağımsız <code>Validator</code>, 6 adet <code>pytest</code> birim testi ve tüm planlarda <strong>0 kural ihlali</strong>.</td>
    </tr>
    <tr>
      <td><strong>5. Görselleştirme / Etkileşim</strong></td>
      <td class="center"><strong>15</strong></td>
      <td>Fransızca <strong>Pygame</strong> uygulaması: 3 mod (Naïf/Coop. A*/CBS), adım adım kontrol, duvar &amp; ajan sürükle-bırak, VS Code açılır karar ağacı, <strong>Graphe CT (G)</strong>.</td>
    </tr>
    <tr>
      <td><strong>6. Deneysel Değerlendirme ve Tartışma</strong></td>
      <td class="center"><strong>20</strong></td>
      <td>5 klasik senaryo + 84 rastgele ölçeklenebilirlik haritası (k=2..14) + 36 heuristik ablation haritası + 4 adet 300 DPI grafik + sınırlar analizi.</td>
    </tr>
  </tbody>
</table>

<div class="box box-amber">
  <div class="box-title">Sunum Kuralı (Önemli!)</div>
  Hocanın yönergesine göre sunum <strong>10–12 dakika</strong> ve <strong>Fransızca</strong> yapılacaktır.
  <strong>Tüm 4 grup üyesi sunuma katılmak ve projenin tamamından gelebilecek sorulara yanıt verebilmek zorundadır.</strong>
  Bu rehber, ekibin her üyesinin hem kendi kısmını hem de diğer arkadaşlarının anlattığı kısımları tam kavraması için hazırlanmıştır.
</div>

<!-- ==================== SECTION 2 ==================== -->
<h2>2. Eksiksiz Terimler ve Kavramlar Sözlüğü</h2>

<p>Sunumda ve soru-cevapta karşınıza çıkabilecek tüm teknik terimlerin sade Türkçe açıklamaları ve Fransızca karşılıkları:</p>

<table>
  <thead>
    <tr>
      <th style="width: 24%;">Terim (EN / FR)</th>
      <th>Anlamı ve Projemizdeki Rolü</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>MAPF</strong><br/><em>Recherche de chemin multi-agents</em></td>
      <td>Birden fazla ajanın (robotun) paylaşımlı bir ortamda başlangıç noktalarından hedeflerine <strong>çarpışmadan</strong> ve <strong>en düşük maliyetle</strong> ulaşması problemi.</td>
    </tr>
    <tr>
      <td><strong>NP-Hard / NP-Difficile</strong></td>
      <td>Tek ajan için en kısa yol polinom zamanda çözülürken, çok ajan için optimal çözümün bilinen polinom zamanlı algoritması yoktur; ajan sayısı arttıkça arama uzayı üstel büyür.</td>
    </tr>
    <tr>
      <td><strong>Joint State Space (|V|<sup>k</sup>)</strong><br/><em>Espace d'états joint</em></td>
      <td>k ajanın aynı anda bulunabileceği tüm konum kombinasyonları. 10×10 ızgarada (100 kare) 10 ajan için 100<sup>10</sup> = 10<sup>20</sup> olası durum vardır. Her adımda 5<sup>k</sup> farklı eylem kombinasyonu çıkar.</td>
    </tr>
    <tr>
      <td><strong>Vertex Conflict</strong><br/><em>Conflit de sommet</em></td>
      <td>İki farklı ajanın <strong>aynı zaman adımında (t) aynı karede</strong> bulunması: v<sub>i</sub><sup>t</sup> = v<sub>j</sub><sup>t</sup>.</td>
    </tr>
    <tr>
      <td><strong>Edge / Swap Conflict</strong><br/><em>Conflit d'arête</em></td>
      <td>İki ajanın aynı zaman adımında komşu iki kare arasında <strong>karşılıklı yer değiştirmesi</strong> (kafa kafaya iç içe geçme): v<sub>i</sub><sup>t</sup> = v<sub>j</sub><sup>t+1</sup> ve v<sub>i</sub><sup>t+1</sup> = v<sub>j</sub><sup>t</sup>.</td>
    </tr>
    <tr>
      <td><strong>Deadlock</strong><br/><em>Blocage mutuel</em></td>
      <td>Dar koridor veya geçitlerde karşı yönden gelen ajanların birbirinin yolunu tıkayıp ilerleyemez hale gelmesi. Çözmek için bir ajanın geri çekilmesi veya cebe sığınması gerekir.</td>
    </tr>
    <tr>
      <td><strong>Stay-at-Target</strong><br/><em>Rester sur la cible</em></td>
      <td>Hedefine ulaşan bir ajan haritadan kaybolmaz; hedef hücresinde kalır ve o hücreyi işgal etmeye devam eder. Başka bir ajan oradan geçmek isterse geçici olarak kenara çekilip (<code>YIELD</code>) geri dönmelidir.</td>
    </tr>
    <tr>
      <td><strong><code>min_goal_time</code></strong></td>
      <td>Space-Time A*'da bir ajanın hedef hücresinde başka bir ajanın gelecekteki kısıtı/rezervasyonu varsa, o zaman geçmeden hedefe kalıcı kilit (<code>GOAL LOCK</code>) yapmasını engelleyen alt zaman sınırı.</td>
    </tr>
    <tr>
      <td><strong>Sum of Costs (SoC)</strong><br/><em>Coût total cumulé</em></td>
      <td>Tüm ajanların hedeflerine ulaşmak için attığı adımların toplamı: Σ T<sub>i</sub>. Toplam enerji/yakıt maliyetini ölçer. <strong>Bizim CBS algoritmamız SoC'u minimize eder.</strong></td>
    </tr>
    <tr>
      <td><strong>Makespan (MK)</strong><br/><em>Durée totale</em></td>
      <td>En son hedefine ulaşan ajanın varış süresi: max<sub>i</sub> T<sub>i</sub>. Tüm görevin toplam bitiş süresidir.</td>
    </tr>
    <tr>
      <td><strong>Admissible &amp; Consistent Heuristic</strong><br/><em>Heuristique admissible et cohérente</em></td>
      <td>Bir düğümden hedefe kalan gerçek maliyeti <strong>asla aşmayan</strong> tahmin fonksiyonu (h(v) ≤ h*(v)). A*'ın optimal çözüm garantisini korumasının şartıdır.</td>
    </tr>
    <tr>
      <td><strong>True-Distance (BFS)</strong></td>
      <td>Hedeften geriye doğru tek bir BFS ile tüm karelerden hedefe <strong>duvarları dolaşan gerçek en kısa mesafeyi</strong> önceden hesaplayan gelişmiş, kabul edilebilir (admissible) heuristik.</td>
    </tr>
    <tr>
      <td><strong>Reservation Table</strong><br/><em>Table de réservation</em></td>
      <td>Cooperative A*'da öncelikli ajanların hangi kareyi ve ters kenarı hangi t anında kullandığını kaydeden ortak uzay-zaman tablosu.</td>
    </tr>
    <tr>
      <td><strong>Constraint Tree (CT)</strong><br/><em>Arbre de Contraintes</em></td>
      <td>CBS'in üst seviyesindeki ikili arama ağacı. Her düğüm bir kısıt listesi, bu kısıtlara uyan ajan yolları ve toplam SoC maliyetini tutar.</td>
    </tr>
    <tr>
      <td><strong>HL &amp; LL</strong><br/><em>Haut Niveau / Bas Niveau</em></td>
      <td>CBS iki seviyelidir: <strong>HL (High-Level)</strong> CT ağacında çakışma çözer; <strong>LL (Low-Level)</strong> yeni kısıt alan tek ajan için Space-Time A* çalıştırır.</td>
    </tr>
    <tr>
      <td><strong>CAT (Conflict Avoidance Table)</strong><br/><em>Table d'évitement de conflits</em></td>
      <td>Low-Level A*'da eşit f = g+h maliyetli yollar arasından diğer ajanlarla en az çakışanı seçen tie-breaking iyileştirmesi. Optimaliteyi bozmadan CT düğümlerini ciddi oranda azaltır.</td>
    </tr>
    <tr>
      <td><strong>Pruning</strong><br/><em>Élagage</em></td>
      <td>Optimal maliyetten daha pahalıya giden veya geçerli yol bulunamayan (<code>None</code>) CT dallarının daha fazla açılmadan elenmesi.</td>
    </tr>
    <tr>
      <td><strong>Complete vs Sub-optimal</strong><br/><em>Complet vs Sous-optimal</em></td>
      <td><strong>Complete (Tam):</strong> Çözüm varsa mutlaka bulur (CBS). <strong>Sub-optimal:</strong> Çözüm bulur ama en ucuz olmak zorunda değildir (Cooperative A*).</td>
    </tr>
  </tbody>
</table>

<!-- ==================== SECTION 3 ==================== -->
<div class="page-break"></div>
<h2>3. Matematiksel Formülasyon ve Basitleştirme (35 Puan)</h2>

<h3>3.1 Formal Durum-Uzayı Modeli</h3>
<ul>
  <li><strong>Ortam Grafı:</strong> G = (V, E). Burada V ⊆ {0, …, W−1} × {0, …, H−1} engelsiz kareler kümesidir. İki kare u ve v arasında kenar (u, v) ∈ E olması için 4-komşu olmaları gerekir: ‖u − v‖<sub>1</sub> = 1.</li>
  <li><strong>Ajanlar:</strong> A = {a<sub>1</sub>, …, a<sub>k</sub>}. Her a<sub>i</sub> için başlangıç s<sub>i</sub> ∈ V ve hedef g<sub>i</sub> ∈ V verilir (tüm başlangıçlar birbirinden, tüm hedefler birbirinden farklıdır).</li>
  <li><strong>Ayrık Zaman ve Eylemler:</strong> t ∈ ℕ = {0, 1, 2, …}. Her adımda ajan 5 eylemden birini seçer: <code>U(v) = {Haut, Bas, Gauche, Droite, Attendre (WAIT)}</code>.</li>
  <li><strong>Birleşik Durum ve Geçiş:</strong> S<sub>t</sub> = (v<sub>1</sub><sup>t</sup>, …, v<sub>k</sub><sup>t</sup>) ∈ V<sup>k</sup>, başlangıç S<sub>0</sub> = (s<sub>1</sub>, …, s<sub>k</sub>), hedef S<sub>goal</sub> = (g<sub>1</sub>, …, g<sub>k</sub>), geçiş fonksiyonu S<sub>t+1</sub> = T(S<sub>t</sub>, <strong>u</strong><sub>t</sub>).</li>
</ul>

<div class="formula">
  <strong>Vertex Conflict Yasağı:</strong> ∀ i ≠ j, ∀ t ≥ 0 :  v<sub>i</sub><sup>t</sup> ≠ v<sub>j</sub><sup>t</sup><br/>
  <strong>Edge (Swap) Conflict Yasağı:</strong> ∀ i ≠ j, ∀ t ≥ 0 :  ¬( v<sub>i</sub><sup>t</sup> = v<sub>j</sub><sup>t+1</sup>  ∧  v<sub>i</sub><sup>t+1</sup> = v<sub>j</sub><sup>t</sup> )<br/>
  <strong>Amaç Fonksiyonları:</strong>  J<sub>SoC</sub>(Π) = Σ<sub>i=1..k</sub> T<sub>i</sub>   |   J<sub>MK</sub>(Π) = max<sub>1≤i≤k</sub> T<sub>i</sub>
</div>

<h3>3.2 Basitleştirme ve Soyutlama (Gerçek Dünya → 2D Izgara)</h3>
<p>Yönergenin 3. maddesi, yaptığımız basitleştirmenin 4 boyutunu açıkça gerekçelendirmemizi ister:</p>

<table>
  <thead>
    <tr>
      <th style="width: 24%;">Soru (Yönerge)</th>
      <th>Projemizdeki Yanıt</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Neleri basitleştirdik?</strong></td>
      <td>Sürekli 2D/3D uzay → ayrık 2D ızgara; sürekli zaman → birim zaman adımları (t = 0, 1, 2…); 4 yön + bekleme.</td>
    </tr>
    <tr>
      <td><strong>Hangi varsayımları ekledik?</strong></td>
      <td>Homojen noktasal ajanlar (her ajan 1 kare), sabit hız (1 kare/adım), statik/deterministik/tam gözlemlenebilir ortam, kusursuz senkronizasyon, Stay-at-Target.</td>
    </tr>
    <tr>
      <td><strong>Hangi temel zorluklar korundu?</strong></td>
      <td>Sıkı vertex &amp; edge çarpışma engellemesi, üstel |V|<sup>k</sup> durum uzayı, dar koridor deadlock'ları ve optimalite vs hız ödünleşimi (problem hâlâ NP-zor!).</td>
    </tr>
    <tr>
      <td><strong>Neler kapsam dışı bırakıldı?</strong></td>
      <td>Fiziksel kinematik (ivme, atalet, dönüş yarıçapı), çapraz hareketler, sensör gürültüsü, robot arızaları, hareketli engeller ve sürekli yeni görev gelmesi (Lifelong MAPF).</td>
    </tr>
  </tbody>
</table>

<!-- ==================== SECTION 4 ==================== -->
<h2>4. Algoritmaların Çalışma Mantığı (Adım Adım)</h2>

<h3>4.1 Normal A* ile Space-Time A* Arasındaki Fark</h3>
<ul>
  <li><strong>Normal A* (Tek Ajan):</strong> Durum sadece <code>(x, y)</code> konumudur. Zaman yoktur; bir kareye bir kez girilince <code>closed</code> kümesine alınır ve orada beklenemez.</li>
  <li><strong>Space-Time A* (<code>src/space_time_astar.py</code>):</strong> Durum <strong>konum + zaman</strong> ikilisidir: <code>(x, y, t)</code>.
    <ul>
      <li><code>g(s) = t</code> (başlangıçtan geçen adım sayısı) ve <code>f(s) = t + h(pos)</code>.</li>
      <li>5. eylem olarak <strong>WAIT</strong> <code>(x,y,t) → (x,y,t+1)</code> vardır; aynı kareye farklı zamanlarda tekrar girilebilir.</li>
      <li>Üç kısıt tipini kontrol eder: nokta kısıtı <code>(pos, t)</code>, kenar kısıtı <code>(prev, nxt, t)</code> ve kalıcı hedef kısıtı <code>permanent[pos] ≤ t</code>.</li>
      <li><strong><code>min_goal_time</code> Kuralı:</strong> Ajan hedefine (<code>pos == goal</code>) ulaştığında, eğer gelecekte hedef karesi üzerinde kendi kısıtı varsa (<code>t_c</code>), <code>t ≥ t_c + 1</code> olmadan aramayı sonlandıramaz!</li>
    </ul>
  </li>
</ul>

<div class="box box-green">
  <div class="box-title">Heuristikler: Manhattan vs True-Distance (BFS) — Optimalite Neden Bozulmaz?</div>
  <strong>Manhattan:</strong> |r − r<sub>g</sub>| + |c − c<sub>g</sub>|. Hızlıdır ama duvarları görmezden geldiği için A*'ı çıkmaz koridorlara sokar.<br/>
  <strong>True-Distance (BFS) (Varsayılan):</strong> Arama başlamadan önce her ajanın hedefinden geriye doğru tek bir BFS çalıştırılır ve duvarların etrafından dolanan gerçek en kısa mesafe bir tabloda saklanır.
  Diğer ajanlar hiç olmasa bile bir ajan hedefe bu mesafeden daha hızlı gidemeyeceği için h<sub>BFS</sub>(v) ≤ h*(v) (<strong>admissible ve consistent</strong>) şartı kesinlikle korunur — yani <strong>optimalite %100 garanti altındadır</strong>, ama duvarlı haritalarda açılan durum sayısı 4 kata kadar azalır!
</div>

<h3>4.2 Cooperative A* (Prioritized Planning — <code>src/cooperative_astar.py</code>)</h3>
<p><strong>Mantık:</strong> Ajanlara sabit bir öncelik sırası verilir (<code>A0, A1, …, A<sub>k-1</sub></code>). Her ajan Space-Time A* ile yalnızca <strong>bir kez</strong> planlanır:</p>
<ol>
  <li>Önce <code>A0</code> kendi en kısa yolunu bulur ve geçtiği tüm <code>(kare, t)</code> düğümlerini, ters kenarları <code>(pos, prev, t)</code> (takas önlemek için) ve varışından sonraki hedef hücresini (<code>GOAL LOCK: t ≥ T<sub>0</sub></code>) ortak <strong>Rezervasyon Tablosuna</strong> yazar.</li>
  <li>Sıradaki ajanlar kendilerinden önceki tüm ajanların rezervasyonlarına çarpmadan kendi Space-Time A* yollarını bulur.</li>
</ol>

<div class="box box-amber">
  <div class="box-title">Canlı İnceleme: Cooperative A*'da Neden Kenara Çekilme (YIELD) ve Kilitlenme Olur?</div>
  <strong>1) Kenara Çekilme (Entrepôt — A2 vs A5):</strong> A2 (öncelik P3), A5'ten (öncelik P6) önce planlanır ve <code>t=14</code>'te A5'in hedefi olan <code>(4,0)</code>'dan geçeceğini rezerve eder. A5 <code>t=12</code>'de hedefine ulaşsa bile <code>min_goal_time = 15</code> olduğundan duramaz; <code>t=14</code>'te 1 kare yana <code>(4,1)</code>'e çekilip (<code>CÉDER</code>) A2'ye yol verir, <code>t=15</code>'te geri dönüp <code>VERROU CIBLE</code> yapar (maliyeti 12 → 15'e çıkar).<br/>
  <strong>2) Kilitlenme / Eksiklik (Piège Priorité):</strong> A0 (P1) dar koridorun ortasındaki hedefine oturup kalıcı <code>GOAL LOCK</code> koyar. A1 (P2) o koridordan geçmek zorunda olduğu için hiçbir yol bulamaz ve Cooperative A* <strong>başarısız (Échec)</strong> olur!
</div>

<h3>4.3 Conflict-Based Search — CBS (<code>src/cbs.py</code>)</h3>
<p>CBS, <strong>iki seviyeli</strong>, <strong>tam (complete)</strong> ve <strong>garantili optimal (SoC)</strong> bir yapay zekâ algoritmasıdır:</p>
<ul>
  <li><strong>Üst Seviye (High-Level — Best-First Search on Constraint Tree):</strong>
    <ol>
      <li><strong>Kök Düğüm (N0):</strong> Kısıt yoktur; her ajan bağımsız en kısa yolunu bulur ve <code>SoC = Σ T<sub>i</sub></code> hesaplanır.</li>
      <li>Öncelik kuyruğundan (<code>heapq</code>) her zaman <strong>en düşük SoC maliyetli</strong> CT düğümü çekilir.</li>
      <li>Bu düğümdeki yollarda ilk çakışma aranır (<code>find_first_conflict</code>). <strong>Çakışma yoksa</strong> algoritma durur → <strong>garantili optimal çözüm!</strong></li>
      <li><strong>Çakışma varsa (Dallanma):</strong> Örneğin <code>A<sub>i</sub></code> ve <code>A<sub>j</sub></code> t anında v karesinde çarpışıyorsa <strong>2 çocuk düğüm</strong> üretilir: Sol çocukta <code>A<sub>i</sub></code>'ye <code>(v, t)</code> yasağı, sağ çocukta <code>A<sub>j</sub></code>'ye <code>(v, t)</code> yasağı eklenir (kenar çakışmasında <code>u→v</code> ve <code>v→u</code> yasağı).</li>
    </ol>
  </li>
  <li><strong>Alt Seviye (Low-Level) + CAT İyileştirmesi:</strong> Her çocuk düğümde <em>sadece yeni kısıt alan tek ajan</em> için Space-Time A* yeniden çalışır. Öncelik kuyruğunda sıralama <code>(f, cat_conflicts, h, t, pos)</code> şeklindedir: birincil anahtar <code>f</code> kaldığı için optimalite %100 korunur, ancak eşit maliyetli yollar arasından diğer ajanlarla <strong>en az çakışan</strong> yol seçilir (<strong>Conflict Avoidance Table — CAT</strong>). Bu iyileştirme <em>Goulet</em> haritasında CBS'i 5000+ düğüm timeout'undan 1024 düğüme (1.3 sn) düşürmüştür.</li>
  <li><strong>Budama (Pruning) Neden Optimaliteyi Bozmaz?</strong> İki kural vardır: (1) <em>Maliyet/Monotonluk Budaması:</em> Kısıt eklendikçe SoC asla azalmaz. Kuyruktan örneğin <code>SoC=11</code> ile çakışmasız çözüm çekildiği anda kuyrukta bekleyen tüm <code>SoC ≥ 11</code> dallar daha ucuz çözüm veremeyeceği için otomatik budanır. (2) <em>Çözümsüzlük Budaması:</em> Bir çocukta Space-Time A* <code>None</code> dönerse o dal anında kesilir.</li>
</ul>

<!-- ==================== SECTION 5 ==================== -->
<div class="page-break"></div>
<h2>5. Somut Örnek: 8 Düğümlük Tam CT Ağacı İzlemesi</h2>

<p>
  Sunumda CBS'in çalışma mantığını tek bakışta anlatmak için en ideal senaryo <strong>1. Couloir Étroit (Swap)</strong> haritasıdır:
  <code>A0</code> <code>(2,0) → (2,6)</code> (sağa), <code>A1</code> <code>(2,6) → (2,0)</code> (sola) gider; koridorda sadece <code>(1,4)</code> karesinde tek bir sığınma cebi vardır.
</p>

<div class="box box-blue">
  <div class="box-title">Adım Adım 8 CT Düğümünün Gerçek Çalışma İzi (Kök → Optimal Çözüm)</div>
  <ol>
    <li><strong>Racine [N0] (SoC = 12):</strong> Kısıt yok; <code>A0</code> (6 adım) ve <code>A1</code> (6 adım) dümdüz gider → <code>t=3</code>'te <strong>(2,3)</strong>'te çarpışırlar (Vertex). İki çocuk doğar: <code>N1</code> (<code>Non A0@(2,3) t3</code>) ve <code>N2</code> (<code>Non A1@(2,3) t3</code>).</li>
    <li><strong>[N1] (SoC = 13):</strong> <code>A0</code> <code>t=3</code>'te <code>(2,2)</code>'de bekler → <code>t=4</code>'te <code>(2,2)↔(2,3)</code> kafa kafaya takas (Edge) olur → <code>N3, N4</code> (SoC = 14).</li>
    <li><strong>[N2 ★] (SoC = 13 — Kazanan Dal):</strong> <code>A1</code> <code>t=3</code>'te <code>(2,4)</code>'te bekler → <code>t=4</code>'te <code>(2,3)↔(2,4)</code> takas (Edge) olur → <code>N5, N6</code> (SoC = 14).</li>
    <li><strong>[N3], [N4], [N5] (SoC = 14):</strong> CBS Best-First olduğu için <code>SoC=15</code>'e geçmeden tüm <code>SoC=14</code> düğümlerini tüketir; bu 3 düğüm de <code>t=4</code>'te vertex çakışması üretir (çocukları <code>N7..N12</code>, SoC=15, açılmadan elenir).</li>
    <li><strong>[N6 ★] (SoC = 14 — Kazanan Dal):</strong> <code>A1</code>'e <code>(2,4)→(2,3)@t4</code> yasaklandığı için <code>A1</code> <code>(2,4)</code>'te bekler; ama <code>A0</code> <code>t=4</code>'te <code>(2,4)</code>'e girer → <strong>Vertex @(2,4)</strong> → <code>N13</code> ve <code>N14</code> (SoC = 15).</li>
    <li><strong>[N14 ★] (SoC = 15, Makespan = 9 — OPTİMAL ÇÖZÜM!):</strong> <code>A1</code>'e <code>Non A1@(2,4) t4</code> de eklenince <code>A1</code> Space-Time A* ile <strong>t=4'te (1,4) cebine sığınır</strong>, <code>A0</code> altından geçince geri koridora inip hedefine ulaşır. <strong>0 çakışma → CBS durur!</strong></li>
  </ol>
</div>

<div class="fig">
  <img src="{IMG_UI_GRAPH_FULL}" alt="Couloir Etroit Tam Ikili CT Grafi" />
  <div class="fig-caption"><strong>Görsel 1:</strong> Uygulamamızdaki <code>Graphe CT (G)</code> ekranından <em>Couloir Étroit</em> tam ikili Kısıt Ağacı (15 üretilen, 8 açılan düğüm). Altın omurga <code>N0 → N2 → N6 → N14</code>, yeşil yaprak <code>N14 ★ OPTIMAL!</code>.</div>
</div>

<div class="fig">
  <img src="{IMG_UI_TRAP_SPINE}" alt="Piege Priorite Kazanan Omurga Grafi" />
  <div class="fig-caption"><strong>Görsel 2:</strong> <em>Piège Priorité</em> senaryosunda büyük ağaç modu (<em>Branche gagnante + frères</em>). Sağdaki <code>N2</code> dalı başta daha ucuz görünmesine rağmen (<code>Coût=8</code> vs <code>9</code>) 6 alt düğüm açıp çıkmaza/pahalıya düşüyor (<code>6 sous-nœuds élagués</code>); sol omurga optimal çözümü (<code>SoC=11</code>) buluyor.</div>
</div>

<h3>Cooperative A* vs CBS — Özet Karşılaştırma</h3>
<table>
  <thead>
    <tr>
      <th>Özellik</th>
      <th>Cooperative A* (Prioritized)</th>
      <th>Conflict-Based Search (CBS + CAT)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Planlama Stratejisi</strong></td>
      <td>Tek geçişli, sabit öncelik sırasıyla sıralı rezervasyon</td>
      <td>İki seviyeli: Üstte ikili Kısıt Ağacı (CT), altta Space-Time A*</td>
    </tr>
    <tr>
      <td><strong>Tamlık (Completeness)</strong></td>
      <td class="bad">Eksik (Incomplete) — Öncelik kilitlenmesi yaşayabilir</td>
      <td class="good">Tam (Complete) — Çözüm varsa mutlaka bulur</td>
    </tr>
    <tr>
      <td><strong>Optimalite (SoC)</strong></td>
      <td class="bad">Sub-optimal — Öncelikli ajan fedakârlık yapmaz</td>
      <td class="good">Garantili Optimal — Minimum Sum-of-Costs</td>
    </tr>
    <tr>
      <td><strong>Hız &amp; Ölçeklenebilirlik</strong></td>
      <td class="good">Çok hızlı — Yalnızca k adet Space-Time A* çağrısı (~1–17 ms)</td>
      <td class="bad">Dar geçit / yüksek yoğunlukta CT ağacı üstel büyür</td>
    </tr>
    <tr>
      <td><strong>Bellek Karmaşıklığı</strong></td>
      <td class="good">Çok düşük (~15–400 Ko)</td>
      <td class="bad">Açık CT düğümleriyle büyür (~20 Ko – 18+ Mo)</td>
    </tr>
  </tbody>
</table>

<!-- ==================== SECTION 6 ==================== -->
<div class="page-break"></div>
<h2>6. Python Kod Mimarisi ve Dosya Haritası</h2>

<p>Proje <code>/home/alifndk/.gemini/antigravity/scratch/inf444-mapf</code> klasöründe tamamen modüler yapıda geliştirilmiştir. Hoca kodun herhangi bir parçasını sorarsa doğrudan ilgili dosyayı gösterebilirsiniz:</p>

<table>
  <thead>
    <tr>
      <th style="width: 28%;">Dosya Yolu</th>
      <th>Görevi ve İçindeki Kritik Sınıflar / Fonksiyonlar</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>main.py</code></td>
      <td>Uygulama giriş noktası (<code>python3 main.py</code>). Senaryo/mod seçimi ve rapor görseli almak için <code>--screenshot</code> argümanı.</td>
    </tr>
    <tr>
      <td><code>src/grid.py</code></td>
      <td><code>GridMap</code>, <code>AgentSpec</code>, <code>MAPFInstance</code>. 5 hazır didaktik senaryo ve BFS bağlı bileşen garantili <code>generate_random_instance()</code>.</td>
    </tr>
    <tr>
      <td><code>src/heuristics.py</code></td>
      <td><code>manhattan_distance()</code> ve duvar-duyarlı <code>compute_true_distance_table()</code> (hedeften geriye BFS).</td>
    </tr>
    <tr>
      <td><code>src/space_time_astar.py</code></td>
      <td>Ortak veri yapıları (<code>Constraint</code>, <code>CTStepRecord</code>, <code>AgentStepTrace</code>, <code>SolverResult</code>) ve <code>space_time_astar()</code> (<code>min_goal_time</code> + <code>CAT</code> tie-breaking).</td>
    </tr>
    <tr>
      <td><code>src/cooperative_astar.py</code></td>
      <td><code>solve_cooperative_astar()</code>: Sıralı rezervasyon tablosu, kalıcı hedef kilidi ve <code>_build_agent_decision_trace()</code> (her <em>t</em> için <code>PAS/ATTENTE/DÉTOUR/CÉDER/CIBLE</code> izi).</td>
    </tr>
    <tr>
      <td><code>src/cbs.py</code></td>
      <td><code>solve_cbs()</code>: High-Level Best-First CT araması, <code>_build_cat()</code>, çocuk düğüm kısıtları, tüm CT ağaç yapısının kaydı (<code>ct_nodes_by_id</code>, <code>ct_children</code>, <code>branch_trace</code>).</td>
    </tr>
    <tr>
      <td><code>src/validator.py</code></td>
      <td><code>find_first_conflict()</code>, <code>find_all_conflicts()</code>, <code>compute_metrics()</code> (SoC, Makespan) ve bağımsız <code>validate_solution()</code> (0 ihlal doğrulayıcı).</td>
    </tr>
    <tr>
      <td><code>ui/app.py</code></td>
      <td><code>MAPFVisualizerApp</code>: 3 sütunlu Fransızca Pygame arayüzü, akıcı animasyon, odak modu (spotlight), duvar &amp; ajan/hedef sürükle-bırak, VS Code açılır gezgin.</td>
    </tr>
    <tr>
      <td><code>ui/ct_graph_view.py</code></td>
      <td><code>CTGraphOverlay</code>: <code>G</code> tuşuyla açılan görsel CT grafı (≤23 düğümde tam ikili ağaç, büyük ağaçlarda kazanan omurga + budanan kardeşler).</td>
    </tr>
    <tr>
      <td><code>experiments/benchmark.py</code></td>
      <td>Tüm otomatik deneyleri çalıştırır, 3 CSV dosyasını ve raporun 4 adet 300 DPI Fransızca grafiğini (<code>experiments/plots/</code>) üretir.</td>
    </tr>
    <tr>
      <td><code>tests/test_solvers.py</code></td>
      <td><code>pytest</code> ile çalışan 6 otomatik doğruluk testi (senaryolar, Piège Priorité, SoC optimalitesi, validator, BFS ≤ Manhattan).</td>
    </tr>
    <tr>
      <td><code>report/main.tex</code></td>
      <td>Overleaf'e hazır 5 sayfalık IEEE 2 sütunlu Fransızca final raporu (<code>report/figures/</code> görselleriyle birlikte).</td>
    </tr>
  </tbody>
</table>

<!-- ==================== SECTION 7 ==================== -->
<h2>7. Pygame İnteraktif Arayüz Tasarımı ve Kullanım Kılavuzu</h2>

<p>Uygulama <strong>3 sütunlu bir analiz stüdyosu</strong> olarak tasarlanmıştır (çalıştırmak için: <code>python3 main.py</code>):</p>

<ul>
  <li><strong>Sol Sütun (2D Izgara Sahnesi):</strong>
    <ul>
      <li>Her karenin sağ alt köşesinde yüksek kontrastlı <code>(r, c)</code> koordinatı (beyaz karede koyu gri, duvarda beyaz).</li>
      <li>Ajanlar <code>Ai</code> (akıcı interpolasyonlu daireler), hedefler <code>Gi</code> (renkli çerçeveler), hedefine ulaşan ajanda <strong>yeşil onay halkası</strong>.</li>
      <li><strong>Zaman-Duyarlı Çakışma İşaretçileri:</strong> Kalabalık olmaması için haritada yalnızca mevcut <code>t</code> anındaki çakışmalar elmasla gösterilir.</li>
      <li><strong>Odak Modu (Spotlight):</strong> Sağdaki listeden bir çakışmaya veya CT düğümüne tıklandığında haritada yalnızca ilgili ajanlar kalın &amp; parlak kalır, diğer ajanlar soluklaşır; harita üstünde tek satır net açıklama şeridi görünür.</li>
      <li><strong>Canlı Harita Düzenleme:</strong> Boş/duvar kareye <strong>sol tık</strong> = duvar ekle/kaldır; <code>Ai</code> üzerine <strong>sol tıkla sürükle veya tıkla-bırak</strong> = ajanı taşı; <code>Gi</code> üzerine <strong>sağ tık</strong> (veya boşsa sol tık) = hedefi taşı! Her değişiklikte iki algoritma anında yeniden hesaplanır.</li>
    </ul>
  </li>
  <li><strong>Orta Sütun (Contrôle &amp; Métriques):</strong>
    <ul>
      <li>5 hazır senaryo (<code>1–5</code>) + <code>6. Aléatoire (R)</code> + <code>- Agent</code> / <code>+ Agent</code> (rastgele ulaşılabilir konumda ajan ekler).</li>
      <li>3 mod: <code>Naïf (Conflits)</code> (çarpışma anında kırmızı <code>COLLISION !</code> patlaması), <code>Coop. A*</code>, <code>CBS (Optimal)</code>.</li>
      <li>Zaman kontrolleri: <code>Début (0)</code>, <code>Pas -1 (←)</code>, <code>Lecture/Pause (Espace)</code>, <code>Pas +1 (→)</code>, hız <code>x1/x2/x4</code>, <code>Trajectoires</code>, <code>Marqueurs</code>.</li>
      <li><strong>Comparaison Directe (Même Carte):</strong> Aynı harita üzerinde <code>Coop. A*</code> vs <code>CBS</code> için 7 canlı metrik (Statut, SoC, Makespan, Temps ms, Nœuds CT, États A*, Mémoire Ko).</li>
    </ul>
  </li>
  <li><strong>Sağ Sütun (VS Code Tarzı Açılır-Kapanır Gezgin + Kaydırma Çubuğu):</strong>
    <ul>
      <li><strong>CBS Modunda (<code>Explorateur CBS</code>):</strong> <code>Branche</code> (kazanan dal, <code>Étape 1 [N2] | 13(+1) | Non A1@(2,3) t3</code> — tıklayınca yeniden planlanan ajanın <code>t=0..T</code> adımları açılır!), <code>Arbre CT</code> (gerçek açılır-kapanır ikili ağaç, <code>▶ / ▼</code>), <code>Naïf</code> ve sağ üstte <strong><code>Graphe CT (G)</code></strong> butonu.</li>
      <li><strong>Coop. A* Modunda (<code>Journal Coop. A*</code>):</strong> <code>Résumé</code> (her ajan VS Code klasörü gibi <code>▶ P5 A4</code> açılır, altında <code>t=0..T</code> boyunca <code>PAS/ATTENTE/DÉTOUR/CÉDER/CIBLE</code> kararları listelenir!), <code>Réservé</code> (kronolojik rezervasyon tablosu), <code>Naïf</code>.</li>
    </ul>
  </li>
</ul>

<div class="fig">
  <img src="{IMG_UI_CBS}" alt="Pygame Arayuzu — CBS Modu ve Spotlight" />
  <div class="fig-caption"><strong>Görsel 3:</strong> <em>Entrepôt (8 Agents)</em> haritasında CBS modu. Sağdan <code>Étape 3 [N9]</code> seçili olduğu için haritada yalnızca <code>A0, A4, A5</code> odaklanmış durumda ve harita üstünde kısıt + çakışma özeti görünüyor.</div>
</div>

<div class="fig">
  <img src="{IMG_UI_CA_TREE}" alt="Pygame Arayuzu — Coop A* Acilir Karar Agaci" />
  <div class="fig-caption"><strong>Görsel 4:</strong> <em>Entrepôt</em> haritasında Cooperative A* → <code>Résumé</code> sekmesinde <code>▼ P5 A4</code> açılmış hali: her zaman adımında ajanın neden beklediği (<code>ATTENTE</code>) ve <code>t=14</code>'te <code>A0</code>'a nasıl yol verdiği (<code>CÉDER</code>) tek tek görülebiliyor.</div>
</div>

<!-- ==================== SECTION 8 ==================== -->
<div class="page-break"></div>
<h2>8. Doğrulama Testleri ve Deneysel Benchmarkların Detaylı Açıklaması</h2>

<h3>8.1 Bağımsız Doğrulayıcı ve 6 Birim Test (<code>tests/test_solvers.py</code>)</h3>
<p><code>python3 -m pytest -v</code> komutuyla ~0.47 saniyede koşan 6 otomatik test, kodun hatasız çalıştığını kanıtlar:</p>
<ol>
  <li><code>test_cbs_solves_all_builtin_scenarios_validly</code> — CBS 5 senaryonun 5'ini de 0 ihlalle çözer.</li>
  <li><code>test_cooperative_astar_solves_standard_scenarios_validly</code> — Cooperative A* standart 4 senaryoyu 0 ihlalle çözer.</li>
  <li><code>test_cooperative_trap_shows_cbs_completeness_advantage</code> — <em>Piège Priorité</em> haritasında Coop. A* başarısız olurken CBS çözer.</li>
  <li><code>test_cbs_is_never_worse_than_cooperative_astar_on_soc</code> — 5 rastgele haritada CBS SoC ≤ Coop. A* SoC olduğu doğrulanır.</li>
  <li><code>test_validator_detects_vertex_and_edge_conflicts</code> — Doğrulayıcının kasıtlı çarpışmayı yakaladığı test edilir.</li>
  <li><code>test_cbs_true_distance_expands_fewer_or_equal_nodes_than_manhattan</code> — True-Distance BFS'in aynı optimal SoC ile daha az A* düğümü açtığı doğrulanır.</li>
</ol>
<p>Bağımsız <code>validate_solution()</code> fonksiyonu her çözülen planda başlangıç/hedef doğruluğunu, engel kontrolünü, adım mesafesinin ≤1 olduğunu ve tüm zaman adımlarında <strong>0 vertex / 0 edge çakışmasını</strong> teyit eder.</p>

<h3>8.2 Rapor Tablo II — 5 Didaktik Senaryo Sonuçları (<code>results_scenarios.csv</code>)</h3>
<p><code>run_builtin_benchmark()</code> ile her iki algoritma 5 sabit senaryoda çalıştırılmıştır (süre <code>time.perf_counter()</code>, bellek <code>tracemalloc</code>, tüm çözümlerde <strong>0 violation</strong>):</p>

<table>
  <thead>
    <tr>
      <th>Senaryo</th>
      <th>Algoritma</th>
      <th class="center">Çözüldü</th>
      <th class="num">SoC</th>
      <th class="num">Makespan</th>
      <th class="num">Süre (ms)</th>
      <th class="num">HL (CT)</th>
      <th class="num">LL (A*)</th>
      <th class="num">Bellek (Ko)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Couloir Étroit (2)</strong></td>
      <td>Coop. A* / CBS</td>
      <td class="center">Oui / Oui</td>
      <td class="num">15 / 15</td>
      <td class="num">9 / 9</td>
      <td class="num">0.60 / 2.87</td>
      <td class="num">0 / 8</td>
      <td class="num">22 / 191</td>
      <td class="num">13.8 / 26.5</td>
    </tr>
    <tr>
      <td><strong>Piège Priorité (2)</strong></td>
      <td>Coop. A* / CBS</td>
      <td class="center"><span class="bad">Non</span> / <span class="good">Oui</span></td>
      <td class="num">– / <span class="good">11</span></td>
      <td class="num">– / <span class="good">6</span></td>
      <td class="num">0.87 / 3.40</td>
      <td class="num">0 / 14</td>
      <td class="num">143 / 243</td>
      <td class="num">30.8 / 19.5</td>
    </tr>
    <tr>
      <td><strong>Carrefour (4)</strong></td>
      <td>Coop. A* / CBS</td>
      <td class="center">Oui / Oui</td>
      <td class="num">29 / 29</td>
      <td class="num">8 / 8</td>
      <td class="num">0.71 / 13.81</td>
      <td class="num">0 / 32</td>
      <td class="num">40 / 776</td>
      <td class="num">13.7 / 62.9</td>
    </tr>
    <tr>
      <td><strong>Goulet (4)</strong></td>
      <td>Coop. A* / CBS</td>
      <td class="center">Oui / Oui</td>
      <td class="num">42 / 42</td>
      <td class="num">13 / 13</td>
      <td class="num">1.67 / 1333.3</td>
      <td class="num">0 / 1024</td>
      <td class="num">129 / 93 616</td>
      <td class="num">32.5 / 2358.7</td>
    </tr>
    <tr>
      <td><strong>Entrepôt (8)</strong></td>
      <td>Coop. A* / CBS</td>
      <td class="center">Oui / Oui</td>
      <td class="num">130 / <span class="good">116</span></td>
      <td class="num">18 / 18</td>
      <td class="num">4.59 / 45.26</td>
      <td class="num">0 / 40</td>
      <td class="num">409 / 2 152</td>
      <td class="num">73.9 / 129.6</td>
    </tr>
  </tbody>
</table>

<h3>8.3 Rapor Figure 2 &amp; Figure 3 — Ölçeklenebilirlik Deneyi (<code>results_scaling.csv</code>)</h3>
<p>
  <strong>Deney düzeneği (<code>run_scaling_benchmark</code>):</strong> <code>10×10</code> ızgara, <code>%15</code> rastgele engel, ajan sayısı
  <code>k ∈ {{2, 4, 6, 8, 10, 12, 14}}</code>. Her <em>k</em> için sabit seed ile (<code>1000 + 100k + trial</code>) <strong>12 rastgele ama bağlantılı harita</strong>
  üretildi (toplam <strong>84 harita</strong>). CBS sınırı: <code>timeout = 2000 ms</code>, <code>max_ct_nodes = 5000</code>.
</p>

<div class="fig">
  <img src="{IMG_FIG1}" alt="Figure 2: Basari Orani ve Calisma Suresi" />
  <div class="fig-caption"><strong>Rapor Figure 2:</strong> <em>Sol:</em> 12 haritada çözülenlerin yüzdesi. <em>Sağ:</em> Ortalama çalışma süresi (logaritmik eksen, kesikli çizgi 2000 ms CBS timeout). k≤8'de iki algoritma da %100 başarılı; k=14'te CBS %58.3'e düşerken (1107 ms) Cooperative A* 5.6 ms ile %100 çözüyor.</div>
</div>

<div class="fig">
  <img src="{IMG_FIG2}" alt="Figure 3: Kesfedilen A* Durumlari ve Bellek Kullanimi" />
  <div class="fig-caption"><strong>Rapor Figure 3:</strong> <em>Sol:</em> Ortalama genişletilen Space-Time A* durum sayısı (log). <em>Sağ:</em> <code>tracemalloc</code> tepe bellek kullanımı (Ko, log). k=14'te CBS 33 224 durum / 1583 Ko; Coop. A* 344 durum / 91.6 Ko.</div>
</div>

<div class="box box-blue">
  <div class="box-title">Dikkat! Hocanın Sorabileceği İnce Detay (k=10, 12'deki Coop. A* Çıkıntısı)</div>
  Figure 2 ve 3'te Cooperative A* eğrisi k=10 ve k=12'de hafif yükselip k=14'te tekrar düşer. <strong>Neden?</strong>
  Çünkü k=10 ve k=12'deki 12 rastgele haritadan <strong>1'er tanesinde</strong> Cooperative A* öncelik kilitlenmesi yaşayıp (<code>%91.7</code>) <code>max_time</code> sınırına kadar tüm uzay-zamanı taradı; bu tek başarısız harita 12 haritanın ortalamasını yukarı çekti. k=14'te 12/12 hızla çözüldüğü için ortalama tekrar düştü.
</div>

<h3>8.4 Rapor Figure 4 — Çözüm Kalitesi: SoC ve Makespan</h3>
<p>
  <strong>Adil Karşılaştırma Kuralı:</strong> <code>benchmark.py</code> içinde <code>pd.merge</code> ile <strong>yalnızca HER İKİ algoritmanın da başarıyla çözdüğü ortak haritalar</strong> kıyaslandı (aksi halde CBS'in zor haritalarda timeout olması ortalamayı yapay olarak CBS lehine düşürürdü).
</p>

<div class="fig">
  <img src="{IMG_FIG3}" alt="Figure 4: SoC ve Makespan Kalite Karsilastirmasi" />
  <div class="fig-caption"><strong>Rapor Figure 4:</strong> Ortak çözülen haritalarda ortalama <em>Sum of Costs</em> (sol) ve <em>Makespan</em> (sağ). CBS her k değerinde daha düşük veya eşit SoC bulur (k=12'de 79 vs 91). k=14'te CBS'in Makespan'i 13.1 vs 13.0 çıkabilir çünkü CBS <strong>SoC</strong>'u minimize eder, Makespan'i değil!</div>
</div>

<h3>8.5 Rapor Figure 5 — Heuristik Etkisi / Ablation Study (<code>results_heuristics.csv</code>)</h3>
<p>
  <strong>Deney düzeneği (<code>run_heuristic_ablation</code>):</strong> <code>12×12</code> ızgara, <code>6</code> ajan, engel yoğunluğu <code>%10, %20, %30</code>, her yoğunlukta <strong>12 rastgele harita</strong> (toplam 36 harita). Aynı haritalarda CBS hem <strong>Manhattan</strong> hem <strong>True-Distance (BFS)</strong> ile çalıştırıldı.
</p>

<div class="fig">
  <img src="{IMG_FIG4}" alt="Figure 5: Manhattan vs True-Distance BFS Ablation" />
  <div class="fig-caption"><strong>Rapor Figure 5:</strong> %10 engelde ortam açık olduğu için iki heuristik benzerdir. Ancak <strong>%20 engelde</strong> True-Distance (BFS) keşfedilen A* durumlarını <strong>4.2 kat azaltır</strong> (42 456 → 10 002) ve CBS'i <strong>2.4 kat hızlandırır</strong> (149.5 → 62.1 ms). %30 engelde kazanç belirgin biçimde devam eder (70 984 → 45 808 durum).</div>
</div>

<!-- ==================== SECTION 9 ==================== -->
<div class="page-break"></div>
<h2>9. 4 Kişilik Fransızca Sunum Planı (10–12 Dk) ve Soru-Cevap Kalkanı</h2>

<h3>9.1 Dakika Dakika Rol Dağılımı</h3>
<table>
  <thead>
    <tr>
      <th style="width: 17%;">Konuşmacı</th>
      <th style="width: 11%;">Süre</th>
      <th>Anlatılacak Bölümler ve Anahtar Noktalar</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Üye 1</strong><br/><em>Problem &amp; Model</em></td>
      <td class="center">2 dk 30 sn</td>
      <td>MAPF tanımı (depo robotları, dronelar), neden NP-zor (|V|<sup>k</sup>, 5<sup>k</sup>, deadlock), matematiksel formülasyon (G=(V,E), 5 eylem, Stay-at-Target, Vertex/Edge denklemleri, SoC &amp; Makespan) ve Basitleştirme Tablosu.</td>
    </tr>
    <tr>
      <td><strong>Üye 2</strong><br/><em>Yapay Zekâ Teknikleri</em></td>
      <td class="center">3 dk 00 sn</td>
      <td>Normal A* vs Space-Time A* (<code>WAIT</code>, <code>min_goal_time</code>), Manhattan vs True-Distance (BFS) heuristiği, Cooperative A* (hızlı ama incomplete/sub-optimal), CBS iki seviyeli yapı + CAT tie-breaking + Budama (Pruning).</td>
    </tr>
    <tr>
      <td><strong>Üye 3</strong><br/><em>Canlı Pygame Demo</em></td>
      <td class="center">3 dk 00 sn</td>
      <td>
        <code>python3 main.py</code> ile 4 kısa sahne:<br/>
        1) <strong>1. Couloir:</strong> <code>Naïf</code> modda çarpışma → <code>CBS</code> → <strong><code>Graphe CT (G)</code></strong> tam ikili ağaç.<br/>
        2) <strong>2. Piège Priorité:</strong> <code>Coop. A*</code> kırmızı başarısızlık → <code>CBS</code> + <code>G</code> ile kazanan omurga &amp; pruning.<br/>
        3) <strong>5. Entrepôt:</strong> <code>Coop. A* → Résumé → ▼ P5 A4</code> (<code>ATTENTE/CÉDER</code>) ve <code>CBS → Branche → Étape 3 [N9]</code> (spotlight).<br/>
        4) <strong>Canlı etkileşim:</strong> Bir ajanı (<code>Ai</code>) sürükleyip taşıma + bir kareye duvar koyup anlık yeniden hesaplama!
      </td>
    </tr>
    <tr>
      <td><strong>Üye 4</strong><br/><em>Deneyler &amp; Sonuç</em></td>
      <td class="center">2 dk 30 sn</td>
      <td>Bağımsız Validator (0 ihlal), Tablo II (Entrepôt 130→116 SoC, Goulet 1024 CT), Figure 2–4 (ölçeklenebilirlik &amp; SoC farkı), Figure 5 (BFS 4.2× durum / 2.4× hız), sınırlar, ECBS perspektifi ve AI araçları beyanı.</td>
    </tr>
  </tbody>
</table>

<h3>9.2 Hocanın Sorabileceği 10 Zor Soru ve Hazır Cevaplar</h3>

<div class="qa-card">
  <div class="qa-q">S1: True-Distance (BFS) heuristiği CBS'in optimalitesini bozmuyor mu?</div>
  <p class="qa-a">Hayır. Tek bir ajanın diğer ajanlar yokken duvarları dolaşarak hedefe gidebileceği en kısa mesafe, diğer ajanlar varken gideceği gerçek mesafeden her zaman küçük veya eşittir (h<sub>BFS</sub>(v) ≤ h*(v)). Dolayısıyla <strong>admissible ve consistent</strong>'tır; optimalite %100 korunur.</p>
  <div class="qa-fr">FR: « Non, car la distance BFS sans autres agents est toujours inférieure ou égale au coût réel avec collisions (h_BFS ≤ h*). Elle est donc admissible et cohérente, ce qui préserve l'optimalité. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S2: CBS'in Sum-of-Costs (SoC) için optimal olduğu nasıl garanti edilir?</div>
  <p class="qa-a">Her çakışmada iki ajandan en az biri o kare/kenarda bulunamayacağı için ikili dallanma hiçbir geçerli çözümü dışlamaz. CT düğümleri öncelik kuyruğunda artan SoC sırasıyla (Best-First) açıldığı için kuyruktan çekilen ilk çakışmasız düğüm kesinlikle minimum SoC'tur.</p>
  <div class="qa-fr">FR: « À chaque conflit, au moins un des deux agents doit être contraint, donc aucune solution valide n'est exclue. Comme l'arbre CT est exploré par Best-First sur le SoC croissant, le premier nœud sans conflit extrait est garanti optimal. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S3: CAT (Conflict Avoidance Table) eklemek optimaliteyi etkiler mi?</div>
  <p class="qa-a">Hayır. Space-Time A* öncelik kuyruğunda birincil sıralama anahtarı hâlâ f = g + h'dir. CAT yalnızca aynı optimal f değerine sahip yollar arasında ikincil tercih (tie-breaking) olarak çalışır.</p>
  <div class="qa-fr">FR: « Non, car la clé principale de la file de priorité reste f = g + h. La table CAT intervient uniquement en second critère (bris d'égalité) entre des chemins de même coût optimal. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S4: Graphe CT'de "sous-nœuds élagués (pruned)" neye göre budandı?</div>
  <p class="qa-a">İki kurala göre: (1) Monotonluk: Kısıt eklendikçe SoC asla azalmaz. Optimal çözüm bulunduğunda maliyeti ona eşit/büyük bekleyen dallar daha iyi çözüm veremeyeceği için elenir. (2) Çözümsüzlük: Space-Time A* yol bulamazsa (<code>None</code>) dal hemen kesilir.</p>
  <div class="qa-fr">FR: « Par monotonie du coût SoC (dès qu'une solution sans conflit est extraite, les branches de coût supérieur ou égal sont élaguées) et par infaisabilité lorsque Space-Time A* ne trouve aucun chemin. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S5: Goulet d'Étranglement haritasında 6 ajanla CBS neden timeout oldu?</div>
  <p class="qa-a">Tek hücrelik kapıdan 6 ajanın geçiş sıralaması çok sayıda eşdeğer maliyetli simetrik çakışma üretir. Standart CBS (Disjoint Splitting / Corridor Symmetry Breaking olmadan) optimaliteyi kanıtlamak için bu üstel (2<sup>d</sup>) dalların hepsini denemek zorunda kalır.</p>
  <div class="qa-fr">FR: « C'est l'explosion combinatoire due aux symétries dans un passage d'une seule cellule : sans techniques de cassage de symétrie (Disjoint Splitting), CBS doit explorer de nombreux ordres de passage de même coût. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S6: Figure 4'te k=14 için CBS'in Makespan'i neden Cooperative A*'dan 0.1 büyük çıktı?</div>
  <p class="qa-a">Çünkü bizim CBS uygulamamız <strong>Sum of Costs (SoC)</strong> fonksiyonunu minimize ediyor, Makespan'i değil. Bazen toplam maliyeti azaltmak için tek bir ajanı 1 adım daha dolaştırmak daha düşük SoC (ama 1 adım yüksek Makespan) verir.</p>
  <div class="qa-fr">FR: « Parce que notre CBS optimise le Sum-of-Costs (SoC) et non le Makespan : minimiser la somme globale peut parfois allonger légèrement le chemin d'un seul agent. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S7: Figure 4'te neden sadece her iki algoritmanın da çözdüğü haritaları kıyasladınız?</div>
  <p class="qa-a">Adil karşılaştırma (fair comparison) için. CBS zor haritalarda timeout olduğunda, eğer CBS'in sadece kolay haritalarını Cooperative A*'ın tüm haritalarıyla kıyaslasaydık CBS ortalaması yapay olarak düşük görünürdü.</p>
  <div class="qa-fr">FR: « Pour garantir une comparaison équitable : inclure les instances où CBS a expiré biaiserait la moyenne en faveur des instances faciles. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S8: Cooperative A*'da bir ajan hedefine vardıktan sonra nasıl kenara çekilebiliyor (YIELD)?</div>
  <p class="qa-a">Space-Time A* başlamadan önce hedefteki gelecek rezervasyonlara bakarak <code>min_goal_time</code> hesaplar. Ajan hedefe erken ulaşsa bile o zaman geçene kadar kalıcı kilit koyamaz; yüksek öncelikli ajan geçerken yana çekilip sonra hedefine geri döner.</p>
  <div class="qa-fr">FR: « Grâce à la contrainte min_goal_time : l'agent ne peut pas verrouiller sa cible tant qu'un agent prioritaire doit la traverser plus tard ; il s'écarte temporairement puis y revient. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S9: Çözümlerin gerçekten çarpışmasız olduğundan nasıl emin oldunuz?</div>
  <p class="qa-a">Algoritmalardan tamamen bağımsız bir <code>validate_solution()</code> doğrulayıcısı yazdık. Başlangıç, hedef, engel, adım sürekliliği ve Stay-at-Target altında tüm zaman adımlarında vertex &amp; edge çakışmasını kontrol ediyor; tüm deneylerimizde <strong>0 ihlal</strong> alındı.</p>
  <div class="qa-fr">FR: « Nous avons implémenté un validateur indépendant vérifiant chaque trajectoire (obstacles, continuité, conflits sommet et arête sous Stay-at-Target), confirmant 0 violation sur toutes les solutions. »</div>
</div>

<div class="qa-card">
  <div class="qa-q">S10: Bu projeyi bir sonraki aşamada nasıl geliştirirdiniz?</div>
  <p class="qa-a">CBS tarafında <strong>ECBS (Enhanced CBS — sınırlı alt-optimal)</strong>, <em>Cardinal Conflicts</em> ve <em>Disjoint Splitting</em> ekleyerek dar boğazlardaki üstel büyümeyi kırmak; Cooperative A* tarafında ise <strong>Priority-Based Search (PBS)</strong> ile dinamik öncelik sırası aramak.</p>
  <div class="qa-fr">FR: « Intégrer ECBS (sous-optimal borné) et le cassage de symétrie (Disjoint Splitting) pour CBS, et remplacer l'ordre fixe de Cooperative A* par Priority-Based Search (PBS). »</div>
</div>

<div class="box box-red">
  <div class="box-title">Sunum Günü İçin Son Kontrol Listesi</div>
  <ul>
    <li>Sunumdan önce <code>ui/app.py</code> içindeki CBS <code>timeout_sec</code> değerinin <strong>10.0 sn</strong> olduğundan emin olun (canlı demoda ağır haritada pencere donmaması için!).</li>
    <li>Terminalde <code>cd inf444-mapf &amp;&amp; python3 main.py</code> ile uygulamanın açıldığını önceden test edin.</li>
    <li>Overleaf'te derlenen final raporun <strong>en fazla 5 sayfa</strong> olduğunu ve Bölüm VII (AI araçları beyanı) içerdiğini kontrol edin.</li>
  </ul>
</div>

</body>
</html>
"""

def main() -> None:
    rendered = (
        HTML.replace("{{", "{")
        .replace("}}", "}")
        .replace("{IMG_UI_CBS}", IMG_UI_CBS)
        .replace("{IMG_UI_GRAPH_FULL}", IMG_UI_GRAPH_FULL)
        .replace("{IMG_UI_CA_TREE}", IMG_UI_CA_TREE)
        .replace("{IMG_UI_TRAP_SPINE}", IMG_UI_TRAP_SPINE)
        .replace("{IMG_FIG1}", IMG_FIG1)
        .replace("{IMG_FIG2}", IMG_FIG2)
        .replace("{IMG_FIG3}", IMG_FIG3)
        .replace("{IMG_FIG4}", IMG_FIG4)
    )
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    weasyprint.HTML(string=rendered, base_url=str(ROOT)).write_pdf(str(OUT_PDF))
    print(f"PDF generated successfully: {OUT_PDF} ({OUT_PDF.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

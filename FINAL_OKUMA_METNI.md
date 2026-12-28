# YZM-A615 Final Sunumu — Baştan Sona Eş Zamanlı Konuşma Metni (10–12 Dakika)

> **Kullanım:** Bu metin `FINAL_SUNUM.pptx` dosyasındaki **`1 / 13` → `13 / 13`** slaytlarıyla birebir aynı sıradadır. Telefondan rahatça okuyabilirsin. Köşeli parantez içindeki yerler senin ekranda yapacağın tıklamalardır.

---

## Slayt 1 — Kapak · `1 / 13` (30 sn)
"Merhaba hocam, arkadaşlar. Ben Enes Gadiş. Kırmızı Hap yolunda, Dikey 3 kapsamında geliştirdiğim **GADAgent-Gate** projesinin final teslimini sunacağım. Pratik geliştirici kullanımını doğrudan **`Git Hooks (pre-commit / pre-push)` ve `Açık PR Kontrolü`** üzerine oturttuk; bugün size 7 Aralık'tan bugüne tüm yolculuğumuzu ve canlı `git commit` hook demomuzu göstereceğim."

---

## Slayt 2 — Projenin Baştan Sona Yolculuğu · `2 / 13` (1 dk)
"Projemiz 4 net aşamadan geçti:
- **Faz 1 (7 Aralık):** Kırmızı Hap yolunu seçtik, TypeSafe Jev JSON sözleşmesini, deterministik 39×39 TRIZ matrisini ve güvenlik eşiklerini kurduk.
- **Faz 2 (14 Aralık):** Ücretsiz Gemini 3.5 köprüsüyle ilk canlı 40 koşuyu yaptık, Git `merge-tree` + AST imza kontrolünü ve masaüstü IDE kokpitimizi ürettik.
- **Dönüm Noktası (17 Aralık):** Hocamızın yönlendirmesiyle odağı keskinleştirdik: **tek başına güvenli ama birleşince yetki açığı doğuran ajan PR çiftleri** (Ayşe/Mehmet vakası). TRIZ'i yazılıma uyarladık ve GitHub Issues / Stack Overflow'u ana kanıt yaptık.
- **Final (28 Aralık):** Gerçek karar modeli **`gemini-decision-1` (`output_tokens: 0`)** ile eval skorumuzu **0.6617'den 0.9614'e** çıkardık ve hocamızın yönlendirmesiyle teslimatı gerçek **`Git Hooks (pre-commit / pre-push) + Açık PR Kontrolü`** (`gadagent.py pr-check`) olarak tamamladık."

---

## Slayt 3 — Başlangıç (Faz 1): Neden Kırmızı Hap & Ne Kurduk? · `3 / 13` (1 dk)
"Başlangıçta yola şu tezle çıktık: *'Elinde çekici olan her şeyi çivi görmemeli.'* Her kapalı seçenekli kararı metin üreten büyük bir LLM'e vermek yerine, **GADAgent-Gate**'i kod yazan bir ajan değil, ajanların önünde duran bir **kontrol ve yönlendirme kapısı** olarak tasarladık.

Faz 1'de ham kaynak kodunu modele göndermeyen, `other_none` zorunluluğu olan ve `Stale > 300 sn`, `MIN_CONFIDENCE 0.75`, `AMBIGUITY_GAP 0.15`, `CONFLICT 0.30` eşiklerini uygulayan çekirdeği kurduk. Altta gördüğünüz **Bilgelik Üçgeni (Bedel · Ölçü · Âkıbet)** ise tasarımımızın omurgası: hatalar kurala dönüşür (**Bedel**), güven düşükse 'şimdi değil' der (**Ölçü**) ve son imza her zaman insanda kalır (**Âkıbet**)."

---

## Slayt 4 — Faz 2'de Ne Yapıldı & Hangi Zorluklar Çıktı? · `4 / 13` (1 dk)
"Faz 2'ye geçtiğimizde 3 gerçek zorlukla yüzleştik ve bunlardan çok şey öğrendik:
1. **Üretken LLM sınırı:** Ücretsiz Gemini 3.5 JSON üretimiyle **1278 ms** gecikme, **0.3450** kalibrasyon hatası ve **%87.5** sıra yanlılığı gördük. Bu bize *'üretken LLM ≠ System 1'* tezini kendi verimizle kanıtladı.
2. **TRIZ ve patent düzeltmesi:** Klasik TRIZ'deki mekanik terimleri fark edip hem 39 parametreyi hem 40 ilkeyi yazılıma uyarladık. Sabit patent listesindeki bir ID'nin ilgisiz çıktığını yakalayıp tamamını sildik ve resmi **EPO OPS 3.2** + **GitHub Issues / Stack Overflow** bağlantısına geçtik.
3. **IDE kokpiti & EXE:** Terminal çıktısını Tech Lead'in tek ekranda kanıt görüp imzalayabileceği masaüstü Windows uygulamasına dönüştürdük (`0 .env` sızıntısı)."

---

## Slayt 5 — 17 Aralık Dönüm Noktası: Ayşe / Mehmet Vakası · `5 / 13` (1.5 dk)
"17 Aralık toplantısında hocamızla odağımızı çok net bir probleme daralttık: **ortak sahip eksikliği.**

Ekranda uç örneğimiz olan **Ayşe ve Mehmet vakasını** görüyorsunuz:
- Başlangıçta `require_admin(user)` yönetici olmayanda `ForbiddenError` **hata fırlatıyor**.
- **Ayşe (PR A)** fonksiyonu `True/False` döndürecek hale getiriyor ve eski çağrıların hepsini güncelliyor. Testleri **geçiyor**.
- **Mehmet (PR B)** aynı gün eski alışkanlıkla `delete_customer` ucunu yazıyor ve dönüş değerine bakmadan `require_admin(user)` çağırıyor. Testleri **geçiyor**.
- İkisi farklı dosyalarda olduğu için **Git çakışma görmüyor**, fonksiyon adı ve parametre sayısı değişmediği için **klasik AST 0 uyarı veriyor**, 'Yönetici silebiliyor mu?' testi bile geçiyor.
- Ama birleştikleri anda, **admin olmayan herhangi bir kullanıcı müşteri silebiliyor.**

Bu yüzden araştırma sorumuzu (RQ) ve hipotezimizi (H1: daha yüksek Recall ve **≤ %10** yanlış alarm) bu problem üzerine kurduk."

---

## Slayt 6 — Rakip Konumlandırması: Merget Farkı · `6 / 13` (45 sn)
"En yakın rakibimiz **Merget** (`merget.ai`). Aradaki farkımızı tek cümleyle şöyle özetliyoruz: **Merget PR'ları sıralayıp ardışık CI testiyle birleştirirken, GADAgent-Gate tek başına testleri geçen iki PR'ın birleşince doğuracağı yetki ve davranışsal sözleşme kırılmasını merge öncesinde davranışsal AST + `gemini-decision-1` + TRIZ #2 ile yakalayıp somut düzeltme önerisiyle Tech Lead'e sunar.**"

---

## Slayt 7 — Final 4 Katmanlı Mimari Şema ve Maliyet (`$/task`) · `7 / 13` (1.5 dk)
"Ekranda oklarla bağlı final mimarimiz var:
1. **Git + Davranışsal AST:** Bellekte `git merge-tree` ve Python AST ile `raise → return`, iç koruyucu silinmesi ve imza kırılmasını yakalar; modele sadece metadata (`cross_pr_verification`) gider.
2. **`gemini-decision-1` (`output_tokens: 0`):** Google Decisions API (`POST /v1beta/decisions`) metin üretmeden **~492 ms** refleks hızında `noul`, `choice` ve `score` olasılığı döndürür.
3. **Yazılım TRIZ + Kanıt Katmanı:** **Yalnızca kapı durduğunda** çalışır. Birincil kanıt GitHub Issues / Stack Overflow, ikincil kanıt resmi **EPO OPS 3.2** patentleri (`US12831543B1`). Mann (2005) DOI'si de çalışan `00321.x` bağlantısına düzeltildi.
4. **Tech Lead (HITL) + GitHub Actions CI:** Son karar insanda; yetki açığında `exit 2` ile Merge bloklanır.

Maliyet tarafında örnek görevde büyük model tekrar koşu maliyeti **$0.06708** iken GADAgent kontrat ön-kontrolü **$0.000027** (**%99.96 tasarruf**); canlı ücretsiz `gemini-decision-1` ise **`$0.00` ve `output_tokens: 0`** ile çalışıyor."

---

## Slayt 8 — Pratik Kullanım: Git Hooks (`pre-commit` / `pre-push`) & Açık PR Kontrolü · `8 / 13` (1.5 dk)
"Peki bir geliştirici bu sistemi günlük işinde nasıl kullanıyor? Doğrudan **Git Hooks** ile:
- Tek komutla `python C:\gadagent\gadagent.py install-hook <repo>` çalıştırdığımızda `.git/hooks/pre-commit` ve `.git/hooks/pre-push` kuruluyor.
- Geliştirici kendi dalında normal bir **`git commit`** attığında kanca otomatik devreye giriyor. `HEAD`'e dokunmadan staged dosyaların anlık görüntüsünü alıyor, önce **`main` ile tutarlılığı** kontrol ediyor, ardından bekleyen açık PR'ları (`gh pr list`, GitHub API veya yerel PR listesi) tek tek tarıyor.
- Canlı demoda (`python faz2/demo_git_hook_pr_check.py`):
  - **Test A (Engellenen Commit):** Mehmet `delete_customer` yazıp `git commit` attığında hook şunu söylüyor: ***'Şu anki commit'in `main` ile tutarlılığında sorun yok; ancak bekleyen 3 PR'ı kontrol ettiğimde 2 nolu PR (Ayşe'nin `require_admin` değişikliği) ile birleşince yetki açığı çıkacağını görüyorum!'*** Canlı `gemini-decision-1` riski **0.99**, şiddeti **4.82/5** veriyor, TRIZ #2 çözümünü gösteriyor ve **`git commit`'i durduruyor**.
  - **Test B (Onaylanan Commit):** Mehmet yetki kontrolünü açıkça koruyup tekrar `git commit` attığında 3 açık PR da temiz geçiyor ve commit **`exit 0`** ile tamamlanıyor."

---

## Slayt 9 — Canlı Demo: Ayşe / Mehmet 3 Adım · `9 / 13` (1 dk)
"Bu vakayı 3 adımda gerçekten çalıştırdık:
- **Adım 1:** PR A ve PR B ayrı ayrı testlerini geçiyor; Git ve klasik AST temiz.
- **Adım 2:** İki dal birleşince admin olmayan kullanıcı `cust-42` müşterisini siliyor (`status=200, deleted=True`).
- **Adım 3:** GADAgent-Gate **`HITL_TECH_LEAD_REQUIRED`** (`risk=0.99`, `şiddet=4.84/5`, `exit 2`) ile durduruyor, `app/customers.py:6` satırını işaretliyor ve **TRIZ #2 Ayırma** ile *`require_admin` hata fırlatsın, `is_admin` bool dönsün* diyor. TRIZ #2 uygulandığında ise aynı PR yeşil onay alıyor (`risk=0.01`, `exit 0`)."

---

## Slayt 10 — GitHub Entegrasyonu: `gadagent-demo` (6 Senaryo) & Masaüstü Kokpit · `10 / 13` (1.5 dk)
"Ana proje deposundan ayrı, içinde hiç rapor veya slayt olmayan temiz bir **`enesgadis/gadagent-demo`** deposu oluşturduk. 6 ayrı senaryo klasörü var ve her birinde hatayı anlatan **`HATA_ACIKLAMASI.md`** bulunuyor."

*[Şimdi `GADAgentGate.exe` penceresine geç.]*
1. *[Üst çubukta **`enesgadis/gadagent-demo`** → **`GitHub Çek`** (veya zaten açıksa klasör ağacını göster): "Dallar ve açılır/kapanır klasör ağacı doğrudan GitHub'dan indi."]*
2. *[**`01_ayse_mehmet_yetki_acigi` → `HATA_ACIKLAMASI.md`** aç, sonra sağdan **`cand-s1/mehmet-delete-customer`** → **`Tara`**: "Birleşik yetki açığı, TRIZ #2 çözümü ve yeşil EPO OPS patent rozeti ekranda."]*
3. *[**`cand-s2/mehmet-delete-customer`** → **`Tara`**: "TRIZ #2 sonrası yeşil paralel onay."]*
4. *[**`cand-s4/invoice-fmt`** → **`Tara`**: "Aynı dosyada farklı fonksiyon → TRIZ #1 ile gereksiz kilit açılıyor."]*

*[Slayta dön.]*
"Ayrıca `.github/workflows/gadagent-gate.yml` iş akışıyla gerçek bir GitHub PR açıldığında da aynı kapı otomatik çalışıp yorum yazıyor ve açık varsa `exit 2` ile Merge'ü durduruyor."

---

## Slayt 11 — 40 Koşuluk System 1 Eval: Faz 2 vs. Final · `11 / 13` (1 dk)
"Aynı 40 koşuluk eval protokolünü Faz 2'deki üretken modelle ve finaldeki **`gemini-decision-1`** ile kıyasladığımızda:
- **Bileşik skor:** **`0.6617 → 0.9614 / 1.0000`**
- **Option-Order Bias:** **`0.8750 → 0.0000`** (sıfır sapma)
- **ECE (Kalibrasyon Hatası):** **`0.3450 → 0.0496`**
- **Rejection Correctness:** **`1.0000`**
- **Medyan gecikme:** **`1278 ms → 492.1 ms`**, **`output_tokens: 0`**."

---

## Slayt 12 — 16 PR Çifti (Ön Bulgu), Testler & Hata Günlüğü · `12 / 13` (1 dk)
"16 kontrollü PR çiftinde (8 açık + 8 güvenli) klasik AST ve Tekil PR incelemesi **%0 Recall** verirken, **GADAgent-Gate %100 Recall (8/8)** ve **%0.0 FPR (`≤ %10` hedefi sağlandı)** verdi. Veri seti 16 çift olduğu için bunu dürüstçe **'ön bulgu'** olarak sunuyoruz.

Sol altta şeffaf hata günlüğümüz var: ilk `gemini-decision-1` denememizde `score` yanıtındaki `probabilities` alanı yanlışlıkla `choice` sanılıp şiddet `5.0` çıkmıştı (`%37.5` FPR); JSONL loglarından kök nedenini bulup düzelttiğimizde FPR **`%0.0`** oldu. Ayrıca TRIZ matrisinde `185 / 1521` hücre dolu — boş hücrelere uydurma ilke eklemiyoruz. Sağ altta da 6 uçtan uca test aşamamızın tamamı PASS."

---

## Slayt 13 — Öğrenimler, Kaynakça & Soru-Cevap · `13 / 13` (30 sn)
"Bu dönemden üç büyük mühendislik öğrenimimiz oldu: üretken LLM ≠ System 1; tekil PR incelemesi birleşik yetki açığını görmez; ve gerçek güven ancak canlı doğrulama ile şeffaf hata günlüğünden gelir. Tüm kaynaklarımız ekranda. Dinlediğiniz için teşekkür ederim, sorularınızı alabilirim."

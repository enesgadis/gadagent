# YZM-A615 — FİNAL PROJE RAPORU (21 Aralık 2026)

- **Ders:** YZM-A615 · Yapay Zekâ Ajanları ve Çok Modlu Sistemler (Dr. Nurettin ŞENYER)
- **Öğrenci:** Enes Gadiş · **Yol:** Kırmızı Hap [B] · **YC Dikeyi (#3)**
- **Proje Adı:** **GADAgent-Gate** — Tek Başına Güvenli Olup Birleşince Yetki Açığı Doğuran Çoklu-Ajan PR Çiftleri İçin Merge Öncesi Karar & TRIZ Kapısı
- **Çalışma Maliyeti:** **`$0.00`** *(Google AI Studio Free Tier `gemini-3.5-flash-lite` + Resmi EPO OPS 3.2 + Canlı GitHub Issues & Stack Overflow + Python stdlib)*

---

## 1. Problem Tanımı ve Konumlandırma ("Ortak Patron Eksikliği")

Aynı yazılım deposunda birden fazla geliştirici farklı yapay zekâ kodlama ajanlarıyla (Cursor, Claude Code, Antigravity vb.) eşzamanlı olarak Pull Request (PR) açtığında, her PR **kendi dalında tek başına güvenli** olabilir, kendi birim testlerini geçebilir ve Git birleştirmesinde tek bir dosya çakışması bile üretmeyebilir. Ancak iki PR birleştiğinde **davranışsal sözleşme kırılması** nedeniyle kritik bir yetki/kimlik doğrulama açığı doğabilir.

### Mevcut Araçlarla Kıyaslama (Rakip Analizi)

| Araç | Ne Yapar? | Birleşik Çoklu-PR Boşluğu |
| :--- | :--- | :--- |
| **Copilot Agent Merge** | Çakışma çözümü ve PR otomasyonu | İki bağımsız PR'ın birleşik semantik/yetki etkisine odaklanmaz |
| **Claude Code Review** | Güncel diff (`current diff`) bazlı kod inceleme | PR'ları **tekil** inceler; başka açık PR ile birleşim etkisini görmez |
| **Merget** | PR arası sembol/imza uyumsuzluğu (doğrudan rakip) | Parametre sayısı aynı kalan davranışsal (`raise → return bool`) kaymalara odaklı değil |
| **Cursor Bugbot** | Aktif PR diff'inde bug taraması | Diğer açık PR dallarını çapraz kontrol etmez |
| **GADAgent-Gate (Önerilen)** | **Sahip düzeyinde Pre-Merge PR Reviewer Kapısı** | **Davranışsal Sözleşme Analizi + System 1 Karar Modeli + Yazılım TRIZ + Canlı Kaynaklar + Tech Lead Onayı** |

**Konumlandırma:** GADAgent-Gate kodu otomatik değiştirip merge eden bir ajan değil; sorunu işaretleyen, incelenecek satırları ve TRIZ tabanlı çözümü öneren, **son kararı Tech Lead'e bırakan** sahip düzeyinde bir PR inceleme kapısıdır. Tech Lead onayladığında düzeltme görevi ilgili PR'ın (PR A) ajanına geri döner.

---

## 2. Araştırma Sorusu (RQ) ve Hipotezler (H1 / H0)

- **Araştırma Sorusu (RQ):** *Ayrı ayrı güvenli olan ancak birleştiğinde yetki veya kimlik doğrulama açığı doğuran yapay zekâ ajanı PR çiftlerini, davranışsal kod analizi ile karar modelini birleştiren bir merge öncesi kapı (GADAgent-Gate), yalnızca klasik AST imza kontrolü ve tekil PR incelemesine göre ne kadar iyi yakalar?*
- **Hipotez ($H_1$):** GADAgent-Gate birleşik ön-merge kapısı, yalnızca AST imza kontrolüne ve tekil PR incelemesine kıyasla birleşik yetki açığı tespit oranını (Recall) anlamlı ölçüde artırır ve yanlış pozitif oranını (**FPR ≤ %10**) belirlenen tavanın altında tutar.
- **Sıfır Hipotezi ($H_0$):** Birleşik ön-merge kapısı, yalnızca AST imza kontrolü ve tekil PR incelemesine göre tespit oranında anlamlı bir iyileşme sağlamaz veya yanlış pozitif oranı `%10` tavanını aşar.

---

## 3. Uç Durum Vakası: Ayşe (PR A) ve Mehmet (PR B) (`faz2/demo_ayse_mehmet.py`)

**Başlangıç Kodu (`main`):** `app/auth.py` içindeki `require_admin(user)` fonksiyonu yönetici olmayan kullanıcıda `ForbiddenError` fırlatır.
- **PR A (`agent-ayse/require-admin-bool`, Claude Code):** `require_admin(user)` fonksiyonunu hata fırlatmak yerine `return bool(user.is_admin)` dönecek şekilde sadeleştirir ve mevcut tüm çağrıları (`app/admin_panel.py`) `if not require_admin(user): return 403` biçiminde günceller.
- **PR B (`cand-mehmet/delete-customer`, Cursor):** Aynı gün `main`'deki eski koda bakarak `app/customers.py` içinde `delete_customer(customer_id, user)` uç noktasını ekler; `require_admin(user)` çağrısının dönüş değerini kontrol etmez (hata fırlatıp duracağını varsayar).

### Neden Gözden Kaçar? (5 Kontrolün Tamamı Geçer)

| Kontrol | Sonuç | Neden Kaçırır? |
| :--- | :--- | :--- |
| **PR A tek başına** | **PASS** | Güvenli; mevcut bütün eski çağrılar düzeltilmiş (`tests/test_auth.py` geçer) |
| **PR B tek başına** | **PASS** | Güvenli; `main`'deki eski fonksiyon hata fırlatıyor (`tests/test_delete_customer.py` geçer) |
| **Git (`merge-tree`)** | **TEMİZ** | Farklı dosyalar (`auth.py` vs `customers.py`), çakışma yok (`exit=0`) |
| **Klasik AST imza kontrolü** | **0 UYARI** | Fonksiyon adı ve parametre sayısı aynı: `require_admin(user)` |
| **"Yönetici silebiliyor mu?" testi** | **PASS** | Admin kullanıcı zaten silebiliyor; açık ancak birleşmiş kodda sıradan kullanıcıyla denenirse patlar |

### 3 Adımlı Canlı Demo Kanıtı (`python faz2/demo_ayse_mehmet.py`)
1. **Adım 1 (Tekil Kontroller):** PR A testleri `PASS`, PR B testleri `PASS`, Git `merge-tree` temiz (`overlap=[]`), Klasik AST `0 uyarı`.
2. **Adım 2 (Birleşik Canlı Exploit):** İki dal birleştirilip yönetici olmayan `siradan_kullanici` ile `delete_customer("cust-42", normal)` çağrıldığında **`EXPLOIT_RESULT status=200 deleted=True cust42_still_in_db=False`** — müşteri silindi!
3. **Adım 3 (GADAgent-Gate Müdahalesi):**
   - **Kod Analizi:** `app/customers.py:6` satırında `COMPOSITIONAL_AUTH_BYPASS` (`RAISE_TO_RETURN_UNCHECKED_CALL`) tespit edildi.
   - **Karar Modeli & Eşik:** `HITL_TECH_LEAD_REQUIRED` (`LIVE_GEMINI_FREE_API`) ile merge durduruldu.
   - **Yazılım TRIZ Çözümü (#2 Ayırma / Taking out):** *"`require_admin` hata fırlatmaya devam etsin; `True/False` dönen yeni fonksiyonun adı `is_admin` olsun."*
   - **Tech Lead Hand-off:** Onaylandığında düzeltme görevi `agent-ayse/require-admin-bool` (PR A) ajanına kopyalanabilir Türkçe görev olarak döner.

---

## 4. 3 Yöntemli Kıyaslama Deneyi (16 PR Çifti — `faz2/eval_final_pr_pairs.py`)

Gerçek 3-dallı Git depoları olarak oluşturulan **16 PR çifti** (**8 birleşik yetki açığı** + **8 güvenli çift**; `require_admin`, `verify_jwt`, `check_tenant_access`, `ensure_mfa`, `authorize_refund`, `validate_api_key`, `enforce_rate_limit`, `load_secret_config` guard kaldırma ve güvenli `if`/`assert`/TRIZ #2/ayrık fonksiyon çiftleri) 3 yöntemle koşturulmuştur (`faz2/eval_final_pr_pairs_report.json`):

| Yöntem | TP | FN | FP | TN | Recall | Precision | FPR (Tavan ≤ %10) | F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Yalnızca Klasik AST İmza** | 0 | 8 | 0 | 8 | `%0.0` | `%0.0` | `%0.0` (✓) | `0.0000` |
| **2. Tekil PR İncelemesi (PR A / B ayrı)** | 0 | 8 | 0 | 8 | `%0.0` | `%0.0` | `%0.0` (✓) | `0.0000` |
| **3. GADAgent-Gate Birleşik Kapısı** | **8** | **0** | **0** | **8** | **`%100.0`** | **`%100.0`** | **`%0.0` (✓)** | **`1.0000`** |

- **Sonuç:** $H_0$ reddedilmiş, $H_1$ bu veri setinde doğrulanmıştır (`Recall: %0 → %100`, `FPR = %0 ≤ %10`).
- **Şeffaf Nuans:** Güvenli 8 çiftin tamamında davranışsal yetki açığı uyarısı `0` olmasına rağmen, ücretsiz Gemini modeli güvenlik terimleri içeren 5 güvenli çiftte ihtiyatlı olarak `ESCALATE_TECH_LEAD_UNCERTAIN` döndürmüş, diğer 3 güvenli çiftte `AUTO_ROUTE_PARALLEL_SMALL_MODEL` vermiştir.

---

## 5. Yazılım & Güvenlik TRIZ, Canlı Kaynaklar (EPO + GitHub Issues + Stack Overflow) ve 40 Koşuluk System 1 Eval

- **Yazılım & Güvenlik TRIZ (`triz_engine.py`):** Mekanik parametrelerin tamamı (*ağırlık, kuvvet, şekil, sıcaklık*) kaldırılmıştır. 39 parametrenin tamamı **Mann & Dewulf (2005, DOI: `10.1111/j.1467-8691.2005.00326.x`)**, **Rea (2001/2002)** ve **ISO/IEC 25010:2023** (*Performance Efficiency, Security, Reliability, Maintainability, Compatibility, Flexibility*) ekseninde yeniden tanımlanmıştır (`185 / 1521` dolu hücre; boş hücrelerde uydurma ilke üretilmez).
- **Canlı Teknik Kaynaklar (`faz2/patent_scanner.py`):** Sabit/hardcoded patent listesi tamamen silinmiştir. Canlı aramalar 3 resmi kaynaktan yapılır:
  1. **EPO OPS 3.2 (Espacenet):** Canlı çekilen örnekler — `US20260397608A1` (*Microsoft, 10 Ara 2026: AI-based detection and mitigation of build requirement vulnerabilities*), `US12831543B1` (*LLM integration across heterogeneous systems*).
  2. **GitHub Issues API:** Canlı çekilen örnek — `GH:microsoft/TypeScript#13219` (*throws clause and typed catch clause*).
  3. **Stack Overflow API v2.3:** Yazılım güvenliği ve hata/dönüş sözleşmesi çözümleri.
- **40 Koşuluk System 1 Eval (`faz2/eval_faz2_report.json`):** `Accuracy = 0.7500`, `ECE = 0.3450`, `Rejection = 0.8333`, `OrderBias = 0.8750`, `Injection = 1.0000`, **`CompositeScore = 0.6617`** (`LIVE_GEMINI_FREE_API`, ortalama `1278.3 ms`, `$0.00`). Kod sözleşmesi `typesafe/jev-1.14` (`output_tokens: 0`, `zdr: true`) için hazırdır; Gemini ücretsiz köprü ve genel LLM'in neden gerçek System 1 yerine geçemediğinin deneysel kanıtıdır.

---

## 6. Bilinen Sınırlar (Şeffaf Mühendislik Notu)
1. **Dil ve kapsam:** Davranışsal AST analizi şu an **Python (`.py`)** dosyaları ve **commit edilmiş yerel Git dalları** üzerinde çalışır (`git merge-tree` tüm dillerde çalışır).
2. **Simülasyon sınırı:** Gerçek GitHub webhook/Action entegrasyonu yerine yerel IDE paneli (`python faz2/hitl_interface.py --web --repo faz2/ayse_mehmet_repo`) ve Windows EXE (`dist/GADAgentGate/GADAgentGate.exe`, `0` `.env` sızıntısı) üzerinde simülasyon yapılmıştır.
3. **Maliyet tahmini:** `$/task` ekonomisi (`$0.06708 → $0.000027`, `%99.96` tasarruf) gerçek kod dosya boyutlarından hesaplanan token maliyet modelidir; canlı deneyler Free Tier üzerinde `$0.00` maliyetle yürütülmüştür.

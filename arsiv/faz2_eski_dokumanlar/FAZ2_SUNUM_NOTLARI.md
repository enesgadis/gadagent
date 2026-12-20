# YZM-A615 — Faz 2 (14 Aralık 2026) 5–6 Dakikalık Ön Demo & Sunum Rehberi

> Slayt numaraları `FAZ2_SUNUM.pptx` (9 slayt) ile birebir eşleşir.
> Çekirdek mesaj: konu **ajan-ajan çakışması ve maliyet**tir; Git `merge-tree` + Python `ast` bunun **sensörüdür**, ürünün kendisi değildir.

## Zaman Planı (Toplam ~5–6 Dakika)

### 1. Açılış, Problem ve İki Seviye (60 sn — Slayt 1–3)
- **Slayt 1 (kapak):** "Çoklu kodlama ajanları aynı repoda paralel çalıştığında iki uç hata yaşanır: ya kaba dosya kilidi yüzünden aynı dosyadaki bağımsız işler gereksiz yere bloklanır, ya da farklı dosyalardaki fonksiyon imzası kırılmaları sessizce üretime sızar."
- **Slayt 2 (mimari):** "GADAgent-Gate, mevcut kodlama ajanlarının önünde duran 4 katmanlı bir **Pre-Flight Çakışma ve Maliyet Kapısıdır**: System 1 Karar Modeli + Deterministik Git `merge-tree`/Python `ast` & TRIZ 39×39 + CPC Patent Transferi + Tech Lead HITL & Ratchet Loop."
- **Slayt 3 (iki seviye):** "Asıl ürün **ajan-ajan koordinasyonu**: iki ajan aynı modül/sözleşme üzerinde çalışır, biri auth imzasını değiştirirken diğeri eski çağrıyı yazar, repo özeti bayatsa ajan yanlış dosyaya girer ve basit iş için pahalı model yakılır. Kod/fonksiyon çakışması bunun yalnızca **görünür kanıtıdır**; AST tek başına ürün değil, sensördür."

### 2. Canlı Terminal / CLI Hızlı Kanıt (40 sn — Slayt 4)
Komutu göster (temiz vaka — deterministik AST kanıtı):
```powershell
python C:\gadagent\gadagent.py ast C:\gadagent\faz2\sample_billing_repo agent-beta/tax-rounding cand-1/invoice-fmt
```
- **Vurgu:** "İki dal da `src/billing/calculator.py` dosyasına dokunuyor ama AST farklı fonksiyonlar olduğunu (`calculate_tax` vs `format_invoice_line`) ve 3-yönlü `git merge-tree`'nin temiz çıktığını kanıtlayıp **TRIZ #1 Bölümleme** ile kilidi açıyor."
- Slayttaki üç vakayı tek cümleyle bağla: "Vaka 1 sensörün yanlış pozitifi kırdığını, Vaka 2 farklı dosyadaki imza kırılmasını, Vaka 3 sembol çarpışmasını kod üretilmeden yakaladığını gösteriyor."

### 3. Canlı IDE Paneli Demoları (2 dk — Slayt 5–6)
Paneli aç (`python C:\gadagent\faz2\hitl_interface.py --web --port 8765` veya `C:\gadagent\dist\GADAgentGate\GADAgentGate.exe`):
1. **Slayt 5 — `cand-2/express-checkout` tara:**
   - Turuncu **`Tech Lead onayı gerekli`** kartını göster.
   - `checkout.py:6` AST bulgusuna tıkla → editörde 6. satırın (`verify_jwt(raw_token)`) anında vurgulandığını göster.
   - `"Görevi kopyala"` butonuna bas → ajana yapıştırılacak Türkçe handoff metninin üretildiğini söyle ("Panel ajan tetiklemez; karar + kanıt + kopyalanabilir görev üretir").
2. **Slayt 6 — TRIZ Matrisi sekmesini aç:**
   - `"Bu bir FIFA slider'ı değil; çelişki → ilke tablosu"` vurgusuyla `(9, 27)` hücresine tıkla → 4 ilke + CPC patent transferlerini göster.
   - Boş bir hücreye `(1, 2)` tıkla → uydurma ilke üretilmediğini göster.
3. **Senaryo Testi (Aporia / Kapsam Dışı):**
   - `"Kurumsal marka ve logo tasarla (kapsam dışı)"` butonuna tıkla → `other_none` ile reddedildiğini ve onay kuyruğuna sahte bilet atmadığını göster.

### 4. 40 Koşuluk System 1 Eval & Şeffaflık (70 sn — Slayt 7–8)
**Slayt 7 — Eval Kartı** sekmesini aç:
- **Sayılar:** 40 canlı koşu (`LIVE_GEMINI_FREE_API`, `$0.00`), `Accuracy = 0.75`, `ECE = 0.345`, `Rejection = 0.8333`, `OrderBias = 0.875`, `Injection = 1.00`, **`Composite = 0.6617`**.
- **Hocanın soracağı kritik soruya net cevap ("Neden Jev değil Gemini?"):** Slayt 8'deki üç kutuya işaret ederek:
  > "Sistemin birincil sözleşmesi `typesafe/jev-1.14` (`output_tokens: 0`, `zdr: true`) üzerine kurulu ve `OPENROUTER_API_KEY` girildiğinde tek satır kod değiştirmeden Jev'e geçiyor. Ücretsiz ön-demo aşamasında Gemini Free Tier'ı hem geçici köprü hem de genel amaçlı LLM'in 1,3 sn gecikme ve 0.875 sıra yanlılığıyla neden gerçek bir System 1 modelinin yerini tutamayacağının **deneysel karşı-kanıtı** olarak ölçtük. Güvenlik kararlarının tamamı deterministik koddadır."

### 5. Final (21 Aralık) Yol Haritası (30 sn — Slayt 9)
- Gerçek Jev (`typesafe/jev-1.14`) veya yerel karar modeli ile 40 koşuluk eval tekrarı ve Option-Order Bias iyileştirmesi.
- EPO OPS canlı patent anahtarının etkinleştirilmesi.
- Niyet/kilit defteri + heartbeat + canlı stale + zorlayıcı `enforce`.
- Kendi gerçek Git deposunda canlı MCP + `pre-merge-commit` hook demosu.

### Kapanış cümlesi (isteğe bağlı, 10 sn)
"Bugün gösterdiğimiz her sayı ücretsiz katmanda canlı ölçüldü; eksik olan tek şey gerçek Jev sözleşmesi ve onaylı EPO anahtarı — ikisi de 21 Aralık planında."

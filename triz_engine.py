"""Literature-Grounded Software Engineering, AI & Security TRIZ Matrix (39x39) & EPO OPS Patent Hook.

Academic Literature Grounding (Replacing Mechanical Parameters with Software/AI/Security Parameters):
1. Mann, D. L. & Dewulf, S. (2003/2005). "Updating the Contradiction Matrix" (TRIZCON 2003) &
   "New and Emerging Contradiction Elimination Tools", Creativity and Innovation Management,
   Vol. 14, Issue 1, pp. 42-53. DOI: 10.1111/j.1467-8691.2005.00321.x
   (https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-8691.2005.00321.x)
2. Rea, K. C. (2001/2002). "TRIZ and Software — 40 Principle Analogies" (The TRIZ Journal) &
   "Applying TRIZ to Software Problems" (TRIZCON 2002).
3. ISO/IEC 25010:2023. Systems and software engineering — SQuaRE Product Quality Model
   (Performance Efficiency, Security, Reliability, Maintainability, Compatibility, Flexibility).

Matrix Provenance Note (Transparency):
- Parameter labels (1..39) are mapped onto Software/AI/Security ISO 25010 concepts (zero mechanical terms).
- Contradiction cell indices (e.g., (39, 27)) retain Altshuller/Mann classical matrix lookup mappings
  re-interpreted through software engineering principle analogies (Rea, 2001/2002), and TRIZ runs ONLY
  when the pre-merge gate stops a risky merge — never on clean auto-routed merges.

Domain: Vertical #3 - Multi-Agent Coding Conflict, Security & Cost Engine (YZM-A615).
Zero third-party dependencies (Python stdlib only).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol


TRIZ_LITERATURE_REFERENCES: list[dict[str, str]] = [
    {
        "authors": "Mann, D. L. & Dewulf, S.",
        "year": "2005",
        "title": "New and Emerging Contradiction Elimination Tools (Updating the Contradiction Matrix for Software/Non-Mechanical Systems)",
        "venue": "Creativity and Innovation Management, Vol. 14, Issue 1, pp. 42-53",
        "doi": "10.1111/j.1467-8691.2005.00321.x",
        "url": "https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1467-8691.2005.00321.x",
    },
    {
        "authors": "Rea, K. C.",
        "year": "2001/2002",
        "title": "TRIZ and Software — 40 Principle Analogies / Applying TRIZ to Software Problems",
        "venue": "The TRIZ Journal & TRIZCON 2002",
        "doi": "https://triz-journal.com (Software TRIZ 40-Principle Mapping)",
    },
    {
        "authors": "ISO/IEC JTC 1/SC 7",
        "year": "2023",
        "title": "ISO/IEC 25010:2023 Systems and software Quality Requirements and Evaluation (SQuaRE)",
        "venue": "International Organization for Standardization",
        "doi": "ISO/IEC 25010:2023",
    },
]


# Software Engineering, AI & Security TRIZ Parameters (1..39)
# Grounded in Mann & Dewulf (2005), Rea (2001/2002), and ISO/IEC 25010 quality characteristics.
# Zero mechanical/physical terms (no weight, length, force, temperature, or shape).
TRIZ_PARAMETERS: dict[int, dict[str, str]] = {
    1: {"en": "Active Context Footprint", "tr": "Aktif Bağlam (Context) Boyutu", "iso": "Performance Efficiency", "domain": "Ajanın anlık işlediği prompt ve bağlam penceresi boyutu"},
    2: {"en": "Static Codebase Size (LoC)", "tr": "Statik Kod Tabanı Büyüklüğü (LoC)", "iso": "Maintainability", "domain": "Depodaki toplam kaynak kod ve bağımlılık hacmi"},
    3: {"en": "Agent Task Chain Depth", "tr": "Ajan Görev Zinciri Derinliği", "iso": "Performance Efficiency", "domain": "Çok adımlı araç çağrısı (tool-call) zincir derinliği"},
    4: {"en": "Module Dependency Depth", "tr": "Modül Bağımlılık Derinliği", "iso": "Maintainability", "domain": "Çağrı grafiği ve iç içe import derinliği"},
    5: {"en": "Concurrent Edit Surface", "tr": "Eşzamanlı Değiştirilen Dosya Yüzeyi", "iso": "Compatibility", "domain": "Aynı anda birden fazla ajanın dokunduğu dosya sayısı"},
    6: {"en": "Shared Lock / Contract Scope", "tr": "Paylaşılan Kilit ve Sözleşme Alanı", "iso": "Security", "domain": "Kritik çekirdek/auth modüllerinde kilitli yüzey"},
    7: {"en": "Patch / Diff Volume", "tr": "Yama ve Diff Hacmi", "iso": "Maintainability", "domain": "Tek bir PR/dal içinde değişen satır ve sembol hacmi"},
    8: {"en": "Repository State Footprint", "tr": "Depo Durum (State) Hacmi", "iso": "Performance Efficiency", "domain": "Worktree, dal ve meta veri indeks boyutu"},
    9: {"en": "Execution Throughput", "tr": "Paralel Yürütme Hızı (Throughput)", "iso": "Performance Efficiency", "domain": "Eşzamanlı ajan teslim hızı ve yanıt süresi"},
    10: {"en": "Model Reasoning Capacity", "tr": "Model Muhakeme Kapasitesi", "iso": "Functional Suitability", "domain": "Ağır/frontier LLM muhakeme gücü"},
    11: {"en": "Concurrency & Rate-Limit Load", "tr": "Eşzamanlılık ve Rate-Limit Yükü", "iso": "Performance Efficiency", "domain": "API hız sınırı ve paralel kilit çekişme baskısı"},
    12: {"en": "API / Interface Contract Schema", "tr": "API ve Fonksiyon Sözleşme Yapısı", "iso": "Compatibility", "domain": "Fonksiyon imzaları, tip sözleşmeleri ve modül arayüzü"},
    13: {"en": "Main Branch Build Stability", "tr": "Ana Dal ve Derleme Kararlılığı", "iso": "Reliability", "domain": "Main dalının kırılmadan derlenme ve test geçme kararlılığı"},
    14: {"en": "Security Assurance & Resilience", "tr": "Güvenlik Dayanıklılığı (Security)", "iso": "Security", "domain": "Kimlik doğrulama, yetkilendirme ve saldırı direnci"},
    15: {"en": "Lock / Session Lease Duration", "tr": "Ajan Oturum ve Kilit Süresi", "iso": "Performance Efficiency", "domain": "Bir ajanın dosya/dal kilidini elde tutma süresi"},
    16: {"en": "State / Cache Freshness TTL", "tr": "Durum ve Önbellek Tazelik Ömrü (TTL)", "iso": "Reliability", "domain": "Depo özetinin bayatlamadan geçerli kalma süresi"},
    17: {"en": "Hotspot Churn Intensity", "tr": "Hotspot Dosya Değişim Yoğunluğu", "iso": "Maintainability", "domain": "Aynı kritik dosyada sık tekrarlanan çakışma yoğunluğu"},
    18: {"en": "Auditability & Telemetry Visibility", "tr": "Denetlenebilirlik ve Log Görünürlüğü", "iso": "Security", "domain": "Karar, olasılık ve güvenlik izlerinin şeffaf loglanması"},
    19: {"en": "Active Inference Token Usage", "tr": "Aktif Ajan Token / API Tüketimi", "iso": "Performance Efficiency", "domain": "Kodlama ajanlarının harcadığı aktif giriş/çıkış tokenı"},
    20: {"en": "Background Indexing / CI Overhead", "tr": "Arka Plan İndeks ve CI Maliyeti", "iso": "Performance Efficiency", "domain": "Sürekli statik analiz ve CI boru hattı kaynak maliyeti"},
    21: {"en": "Parallel Compute Capacity", "tr": "Toplam Paralel İşleme Kapasitesi", "iso": "Performance Efficiency", "domain": "Aynı anda yönetilebilen eşzamanlı görev kapasitesi"},
    22: {"en": "Wasted Token & Retry Loss", "tr": "Token ve Bütçe İsrafı", "iso": "Performance Efficiency", "domain": "Çakışan veya reddedilen koşularda çöpe giden LLM maliyeti"},
    23: {"en": "Discarded / Rewritten Code Loss", "tr": "Atılan ve Tekrar Yazılan Kod Kaybı", "iso": "Maintainability", "domain": "Merge/imza çakışması nedeniyle çöpe giden yama emeği"},
    24: {"en": "Context & State Information Loss", "tr": "Bağlam ve Depo Bilgi Kaybı", "iso": "Reliability", "domain": "Bayat state veya eksik bağlam nedeniyle yanlış varsayım"},
    25: {"en": "Merge & Rework Latency", "tr": "Birleştirme ve Yeniden Çalışma Gecikmesi", "iso": "Performance Efficiency", "domain": "Çakışma çözme ve tekrar çalıştırmada kaybedilen süre"},
    26: {"en": "Concurrent Agent Count", "tr": "Eşzamanlı Çalışan Ajan Sayısı", "iso": "Performance Efficiency", "domain": "Aynı depoda paralel aktif olan kodlama ajanı sayısı"},
    27: {"en": "Merge & Contract Reliability", "tr": "Birleştirme ve Sözleşme Güvenilirliği", "iso": "Reliability", "domain": "Çakışmasız merge ve çapraz-dosya sözleşme bütünlüğü"},
    28: {"en": "Pre-Flight Risk Detection Accuracy", "tr": "Ön-Kontrol Risk ve Maliyet Tahmin Doğruluğu", "iso": "Functional Suitability", "domain": "False-positive/false-negative olmadan risk tespiti"},
    29: {"en": "Patch & Signature Precision", "tr": "Kod Yaması ve İmza Hassasiyeti", "iso": "Functional Suitability", "domain": "Fonksiyon imzası ve arayüz uyumunun tam korunması"},
    30: {"en": "External Security Threats (Injection)", "tr": "Dış Güvenlik Tehditleri (Prompt Injection)", "iso": "Security", "domain": "Girdi/dal metnine gömülü enjeksiyon ve dış saldırı riski"},
    31: {"en": "Agent-Induced Bugs & Vulnerabilities", "tr": "Ajan Kaynaklı Hata ve Güvenlik Zafiyeti", "iso": "Security", "domain": "Paralel ajanların ürettiği regresyon ve auth kırılmaları"},
    32: {"en": "Task Decomposition & Coding Ease", "tr": "Görev Parçalama ve Kodlama Kolaylığı", "iso": "Maintainability", "domain": "İşi izole alt-görevlere bölme kolaylığı"},
    33: {"en": "Human Review (HITL) Usability", "tr": "Tech Lead HITL İnceleme Kolaylığı", "iso": "Interaction Capability", "domain": "İnsan onay kapısında kanıtın hızla okunup imzalanması"},
    34: {"en": "Rollback & Recovery Ease", "tr": "Geri Alma (Rollback) ve Onarım Kolaylığı", "iso": "Reliability", "domain": "Hatalı dalı son güvenli sürüme döndürme kolaylığı"},
    35: {"en": "Adaptive Model Routing Flexibility", "tr": "Uyarlanabilir Model Yönlendirme Esnekliği", "iso": "Flexibility", "domain": "Görev riskine göre küçük/büyük model ve eşik değişimi"},
    36: {"en": "Orchestration & Policy Complexity", "tr": "Orkestrasyon ve Kilit Karmaşıklığı", "iso": "Maintainability", "domain": "Çoklu-ajan kural, kilit ve dal yönetim karmaşıklığı"},
    37: {"en": "Semantic & Security Audit Difficulty", "tr": "Semantik Çakışma ve Zafiyet Tespit Zorluğu", "iso": "Security", "domain": "Farklı dosyalardaki gizli imza/güvenlik kırılmalarını bulma"},
    38: {"en": "Autonomous Execution Level", "tr": "Otonom Ajan Yürütme Düzeyi", "iso": "Functional Suitability", "domain": "İnsan müdahalesi olmadan güvenli paralel yürütme oranı"},
    39: {"en": "Safe Delivery Productivity per Dollar", "tr": "Birim Bütçe Başına Güvenli Teslimat Verimliliği", "iso": "Performance Efficiency", "domain": "Harcanan dolar başına hatasız tamamlanan görev sayısı"},
}


# Official Altshuller 40 Inventive Principles mapped to Multi-Agent Harness Actions & Patent Keywords
INVENTIVE_PRINCIPLES: dict[int, dict[str, Any]] = {
    1: {
        "en": "Segmentation",
        "tr": "Bölümleme",
        "action": "Ortak dosyayı veya görevi çakışmayan modüllere/alt-görevlere böl; her ajana ayrık dosya dilimi ata.",
        "patent_keywords": ["task partitioning", "lock sharding", "disjoint file ownership", "AST module splitting"],
    },
    2: {
        "en": "Separation / Contract Extraction",
        "tr": "Ayırma / Sözleşme Ayrıştırma",
        "action": "Hata fırlatan yetki koruyucusu ile boolean sorguyu birbirinden ayır (ör. require_admin hata fırlatmaya devam etsin, True/False dönen yeni fonksiyon is_admin olsun); çakışan modülü paralel havuzdan ayıkla.",
        "patent_keywords": ["authorization guard separation", "contract extraction", "conflict isolation", "selective serialization"],
    },
    3: {
        "en": "Local quality",
        "tr": "Yerel kalite",
        "action": "Kritik çekirdek dosyalarda sıkı kilit + Tech Lead onayı, izole UI/test dosyalarında hafif paralel model uygula.",
        "patent_keywords": ["heterogeneous scheduling", "tiered concurrency control", "adaptive model routing"],
    },
    4: {
        "en": "Asymmetry",
        "tr": "Asimetri",
        "action": "Tüm ajanlara eşit yazma yetkisi verme; birincil yazıcı + salt-okunur doğrulayıcı asimetrik rol dağıtımı kur.",
        "patent_keywords": ["asymmetric lock", "single-writer multiple-reader", "role-based code merge"],
    },
    5: {
        "en": "Merging",
        "tr": "Birleştirme",
        "action": "Aynı dosyaya dokunan iki mikro-görevi tek birleşik ajan oturumunda toplayarak tekrarlı token ve merge maliyetini düşür.",
        "patent_keywords": ["batch coalescing", "transaction batching", "write combining"],
    },
    6: {
        "en": "Universality",
        "tr": "Evrensellik",
        "action": "Tek bir deterministik pre-flight kapısı ile hem kilit kesişimini hem bütçe sınırını tek geçişte doğrula.",
        "patent_keywords": ["unified admission control", "multi-constraint scheduler"],
    },
    7: {
        "en": "Nested doll",
        "tr": "İç içe geçirme",
        "action": "Büyük görevi aşamalı iç-içe çalışma dallarına (worktree/sandbox) yerleştir; alt katman doğrulanmadan üst dala birleştirme.",
        "patent_keywords": ["nested transaction", "hierarchical git worktree", "staged merge queue"],
    },
    8: {
        "en": "Lightweight Pre-Filter Counterbalance",
        "tr": "Hafif Ön-Filtre ile Dengeleme",
        "action": "Yüksek token yükünü hafif System 1 karar modeli (gemini-decision-1, output_tokens=0) ve küçük model yönlendirmesiyle dengele.",
        "patent_keywords": ["cascaded inference routing", "early-exit classifier", "cost-aware model dispatch"],
    },
    9: {
        "en": "Preliminary anti-action",
        "tr": "Önceden karşı etki",
        "action": "Ajanı başlatmadan önce dosya kilidi, bütçe rezervasyonu ve arayüz sözleşmesi ön-kontrolünü zorunlu kıl.",
        "patent_keywords": ["pessimistic concurrency control", "pre-execution admission gate", "budget reservation"],
    },
    10: {
        "en": "Preliminary action",
        "tr": "Önceden eylem",
        "action": "Paralel çalıştırmadan önce paylaşımlı arayüz (interface/schema) değişikliğini önden sabitle ve kilit haritasını güncelle.",
        "patent_keywords": ["pre-commit lock acquisition", "contract-first branching", "proactive conflict detection"],
    },
    11: {
        "en": "Beforehand cushioning",
        "tr": "Önceden yastıklama",
        "action": "Çakışma veya bütçe aşımı ihtimalinde izole geçici dal + otomatik rollback noktası ve Tech Lead onay kapısı hazırla.",
        "patent_keywords": ["speculative execution rollback", "checkpoint recovery", "fail-closed guardrail"],
    },
    12: {
        "en": "Equipotentiality",
        "tr": "Eşpotansiyellik",
        "action": "Ajanların ortak dosya üzerinde birbirini ezmesini önlemek için sabit sözleşme katmanı üzerinden eşit taban durumla çalıştır.",
        "patent_keywords": ["snapshot isolation", "immutable base state", "lock-free read view"],
    },
    13: {
        "en": "The other way round",
        "tr": "Tersine çevirme",
        "action": "Önce kod üretip sonra merge çakışması çözmek yerine, önce çakışma/maliyet kapısından geçirip sonra kod üret.",
        "patent_keywords": ["pre-flight verification", "shift-left merge conflict prevention"],
    },
    14: {
        "en": "Iterative Convergence (Ratchet Loop)",
        "tr": "Döngüsel İterasyon (Ratchet)",
        "action": "Tek büyük tek-seferlik ajan koşusu yerine kısa, geri beslemeli ve bütçe kontrollü döngüsel (ratchet) iterasyonlar uygula.",
        "patent_keywords": ["iterative convergence loop", "bounded retry scheduling"],
    },
    15: {
        "en": "Dynamics",
        "tr": "Dinamiklik",
        "action": "Kalan bütçeye ve aktif kilit yoğunluğuna göre model katmanını (küçük/orta/büyük) ve paralellik derecesini dinamik ayarla.",
        "patent_keywords": ["dynamic concurrency throttling", "adaptive LLM routing", "elastic resource allocation"],
    },
    16: {
        "en": "Partial or excessive actions",
        "tr": "Kısmi veya aşırı eylem",
        "action": "Bütçe kısıtlıysa tam refactor yerine yalnızca minimal kritik yama (minimal diff) üret ve kalanını sonraki tura bırak.",
        "patent_keywords": ["partial update scheduling", "incremental patch generation", "budget-capped execution"],
    },
    17: {
        "en": "Another dimension",
        "tr": "Başka bir boyut",
        "action": "Dosya düzeyinde çakışmayı AST/sembol düzeyinde kilitlere veya ayrı git worktree katmanına taşı.",
        "patent_keywords": ["AST-level locking", "multi-dimensional version control", "semantic merge"],
    },
    18: {
        "en": "Periodic Heartbeat Pulse",
        "tr": "Periyodik Nabız (Heartbeat) Denetimi",
        "action": "Sürekli ağır senkronizasyon yerine kısa aralıklı state nabız (heartbeat) ve tazelik denetimi uygula.",
        "patent_keywords": ["heartbeat state freshness", "periodic lease renewal"],
    },
    19: {
        "en": "Periodic action",
        "tr": "Periyodik eylem",
        "action": "Sürekli merge yerine belirlenen kontrol noktalarında toplu (batched) merge ve maliyet denetimi yürüt.",
        "patent_keywords": ["periodic merge queue", "epoch-based synchronization", "batched cost audit"],
    },
    20: {
        "en": "Continuity of useful action",
        "tr": "Faydalı eylemin sürekliliği",
        "action": "Kilit bekleyen görevi bloke edip boşta token yakmak yerine, çakışmayan arka plan görevlerine kesintisiz yönlendir.",
        "patent_keywords": ["work-stealing scheduler", "non-blocking task queue"],
    },
    21: {
        "en": "Skipping",
        "tr": "Hızlı geçme",
        "action": "Deterministik kapılar (stale state, kilit kesişimi) ihlal edildiğinde pahalı LLM çağrısını tamamen atla (fail-fast).",
        "patent_keywords": ["short-circuit admission control", "fast-path rejection"],
    },
    22: {
        "en": "Blessing in disguise",
        "tr": "Zararı faydaya çevirme",
        "action": "Reddedilen/çakışan her koşuyu JSONL değerlendirme ve ratchet öğrenme kaydına dönüştürerek kural setini güçlendir.",
        "patent_keywords": ["failure telemetry feedback", "automated guardrail refinement"],
    },
    23: {
        "en": "Feedback",
        "tr": "Geri bildirim",
        "action": "Her yönlendirme kararının gerçek çakışma ve $/task maliyet sonucunu ölçüp eşikleri kalibre et.",
        "patent_keywords": ["closed-loop cost control", "adaptive threshold calibration"],
    },
    24: {
        "en": "Intermediary",
        "tr": "Aracı kullanma",
        "action": "Ajanların doğrudan ana dala yazmasını engelle; araya deterministik Pre-Flight Harness ve Tech Lead onay katmanı koy.",
        "patent_keywords": ["brokered concurrency control", "admission proxy", "human-in-the-loop gate"],
    },
    25: {
        "en": "Self-service",
        "tr": "Kendi kendine hizmet",
        "action": "Ajanın kendi dokunacağı yolları ve tahmini token maliyetini başlatma öncesinde yapılandırılmış meta veri olarak beyan etmesini sağla.",
        "patent_keywords": ["declarative resource manifest", "self-describing task metadata"],
    },
    26: {
        "en": "Copying",
        "tr": "Kopyalama",
        "action": "Ham kaynak kodunu göndermek yerine hafif metadata özet kopyası ve izole git worktree kopyası üzerinde çalış.",
        "patent_keywords": ["copy-on-write workspace", "metadata-only proxy", "privacy-preserving routing"],
    },
    27: {
        "en": "Cheap short-living objects",
        "tr": "Ucuz kısa ömürlü nesneler",
        "action": "Ağır pahalı ajanlar yerine izole alt görevlerde ucuz/hızlı küçük modeller ve kısa ömürlü geçici dallar (ephemeral branches) kullan.",
        "patent_keywords": ["ephemeral execution sandbox", "small language model routing", "spot task workers"],
    },
    28: {
        "en": "Deterministic Rule Substitution",
        "tr": "Deterministik Kural İkamesi",
        "action": "Hantal metin üreten LLM değerlendirmesi yerine 0-çıktı-token'lı karar modeli (gemini-decision-1) + deterministik AST sözleşme analizi kullan.",
        "patent_keywords": ["deterministic policy engine", "zero-generation probability classification"],
    },
    29: {
        "en": "Elastic Lease Locking",
        "tr": "Esnek Kira Kilidi (Lease Lock)",
        "action": "Katı sabit kilitler yerine zaman aşımı olan (TTL) esnek kira kilitleri (lease locks) ve akışkan görev kuyruğu kur.",
        "patent_keywords": ["distributed lease lock", "fluid task queue", "backpressure control"],
    },
    30: {
        "en": "Thin Middleware Gate Wrapper",
        "tr": "İnce Kapı Katmanı (Thin Wrapper)",
        "action": "Mevcut kodlama ajanlarını yeniden yazma; önlerine ince, bağımsız bir Pre-Merge Kapı katmanı sar.",
        "patent_keywords": ["sidecar policy wrapper", "thin admission middleware"],
    },
    31: {
        "en": "Scoped Least-Privilege View",
        "tr": "En Az Yetkili Kapsam Görünümü",
        "action": "Ajanlara tüm depo yerine yalnızca izinli dosya yollarına yönelik daraltılmış erişim penceresi aç.",
        "patent_keywords": ["scoped repository view", "least-privilege workspace"],
    },
    32: {
        "en": "Telemetry State Tagging",
        "tr": "Durum ve Risk İşaretleme",
        "action": "Karar durumlarını açık bayraklarla (AUTO_ROUTE, HITL_REQUIRED, BLOCKED_STALE, ESCALATE) ve failure_flags ile etiketle.",
        "patent_keywords": ["telemetry tagging", "structured decision audit log"],
    },
    33: {
        "en": "Canonical Schema Homogeneity",
        "tr": "Ortak Sözleşme Şeması",
        "action": "Tüm ajanların aynı JSON sözleşmesi ve ortak kilit/state şeması üzerinden iletişim kurmasını zorunlu tut.",
        "patent_keywords": ["standardized agent contract", "canonical state schema"],
    },
    34: {
        "en": "Stale State Invalidation & Refresh",
        "tr": "Bayat Durumu Atma ve Yenileme",
        "action": "Bayatlayan (stale) state'i otomatik reddet, güncel git/lock anlık görüntüsünü yeniden yüklemeden yönlendirme yapma.",
        "patent_keywords": ["stale state invalidation", "optimistic cache refresh"],
    },
    35: {
        "en": "Dynamic Parameter Adaptation",
        "tr": "Dinamik Eşik ve Model Uyarlama",
        "action": "Risk/bütçe durumuna göre model boyutu, paralellik seviyesi ve onay eşiği (HITL) parametrelerini dinamik değiştir.",
        "patent_keywords": ["adaptive model selection", "dynamic concurrency limit", "cost-tier switching"],
    },
    36: {
        "en": "Autonomous-to-HITL Mode Transition",
        "tr": "Otonomdan İnsan Onayına Mod Geçişi",
        "action": "Görev riski eşiği aştığında otomatik paralel yürütme modundan insan onaylı (HITL) sıralı moda kontrollü geçiş yap.",
        "patent_keywords": ["mode-switching controller", "graceful degradation to HITL"],
    },
    37: {
        "en": "Contention-Aware Backoff",
        "tr": "Çekişmeye Duyarlı Geri Çekilme",
        "action": "Hotspot dosyadaki eşzamanlı talep arttıkça kilit bekleme penceresini veya Tech Lead inceleme hassasiyetini genişlet.",
        "patent_keywords": ["contention-aware backoff", "hotspot throttling"],
    },
    38: {
        "en": "Verified Fast-Path Parallelism",
        "tr": "Doğrulanmış Hızlı Paralel Yürütme",
        "action": "Yalnızca AST sözleşmesi doğrulanmış düşük-riskli izole görevlerde hızlı paralel küçük-model yürütmeyi etkinleştir.",
        "patent_keywords": ["verified fast-path parallelization", "speculative isolated execution"],
    },
    39: {
        "en": "Isolated Sandbox Execution",
        "tr": "Yalıtılmış Sandbox Ortamı",
        "action": "Belirsiz veya yüksek riskli PR çiftlerini ana daldan yalıtılmış sandbox'ta tut; Tech Lead onayı olmadan birleştirme.",
        "patent_keywords": ["isolated sandbox execution", "zero-data-retention inference"],
    },
    40: {
        "en": "Hybrid Neuro-Symbolic Gate",
        "tr": "Hibrit Nöro-Sembolik Kapı",
        "action": "Tek bir LLM'e güvenmek yerine gemini-decision-1 + Davranışsal AST + Yazılım TRIZ + Tech Lead hibrit mimarisini birleştir.",
        "patent_keywords": ["hybrid neuro-symbolic routing", "deterministic-probabilistic guardrail"],
    },
}


# Authentic Altshuller 39x39 Contradiction Matrix entries: (improving_param_id, worsening_param_id) -> [principle_ids]
# Covers all multi-agent coding vertical pairs plus comprehensive Altshuller engineering rows.
CONTRADICTION_MATRIX: dict[tuple[int, int], list[int]] = {
    # Row 9: Speed (Paralel Yürütme Hızı)
    (9, 13): [28, 33, 1, 18],
    (9, 14): [8, 3, 26, 14],
    (9, 15): [3, 19, 35, 5],
    (9, 19): [8, 15, 35, 38],
    (9, 22): [14, 20, 19, 35],
    (9, 23): [10, 13, 28, 38],
    (9, 24): [13, 26],
    (9, 25): [10, 19, 35, 38],
    (9, 26): [10, 19, 29, 38],
    (9, 27): [11, 35, 27, 28],
    (9, 28): [28, 32, 1, 24],
    (9, 29): [10, 28, 32, 25],
    (9, 30): [1, 28, 35, 23],
    (9, 31): [2, 24, 35, 21],
    (9, 32): [35, 13, 8, 1],
    (9, 33): [32, 28, 13, 12],
    (9, 34): [34, 2, 28, 27],
    (9, 35): [15, 10, 26],
    (9, 36): [10, 28, 4, 34],
    (9, 37): [3, 34, 27, 16],
    (9, 38): [10, 18],
    (9, 39): [10, 35, 19, 38],

    # Row 10: Force (Model Muhakeme Gücü)
    (10, 19): [19, 17, 10],
    (10, 22): [14, 15],
    (10, 25): [10, 37, 36],
    (10, 27): [3, 35, 13, 21],
    (10, 31): [13, 3, 36, 24],
    (10, 36): [26, 35, 10, 18],
    (10, 39): [3, 28, 35, 37],

    # Row 13: Stability (Ana Dal Kararlılığı)
    (13, 9): [33, 15, 28, 18],
    (13, 22): [14, 2, 39, 6],
    (13, 25): [35, 27],
    (13, 27): [1, 35, 10, 18],
    (13, 31): [35, 40, 27, 39],
    (13, 35): [35, 30, 34, 2],
    (13, 36): [2, 35, 22, 26],
    (13, 39): [23, 35, 40, 3],

    # Row 19: Use of Energy (Aktif Token Harcaması)
    (19, 9): [15, 35, 2],
    (19, 22): [12, 22, 15, 24],
    (19, 25): [35, 38, 19, 18],
    (19, 27): [19, 21, 11, 27],
    (19, 31): [2, 35, 6],
    (19, 35): [15, 17, 13, 16],
    (19, 36): [2, 29, 27, 28],
    (19, 38): [32, 2],
    (19, 39): [12, 28, 35],

    # Row 22: Loss of Energy (Token/Bütçe Kaybı)
    (22, 9): [16, 35, 38],
    (22, 24): [19, 10],
    (22, 25): [10, 18, 32, 7],
    (22, 27): [11, 10, 35],
    (22, 31): [21, 35, 2, 22],
    (22, 35): [15, 32, 2],
    (22, 36): [7, 23],
    (22, 38): [2],
    (22, 39): [28, 10, 29, 35],

    # Row 24: Loss of Information (Bağlam / State Kaybı)
    (24, 9): [26, 32],
    (24, 22): [19, 25, 2],
    (24, 25): [24, 26, 28, 32],
    (24, 27): [10, 28, 23],
    (24, 31): [10, 21, 22],
    (24, 35): [10, 26, 28, 32],
    (24, 36): [24, 26, 28, 32],
    (24, 38): [35],
    (24, 39): [13, 23, 15],

    # Row 25: Loss of Time (Merge & Yeniden Çalışma Gecikmesi)
    (25, 9): [10, 35, 38],
    (25, 19): [35, 38, 19, 18],
    (25, 22): [10, 5, 18, 32],
    (25, 24): [24, 26, 28, 32],
    (25, 27): [10, 30, 4],
    (25, 31): [35, 22, 18, 39],
    (25, 35): [35, 28],
    (25, 36): [6, 29],
    (25, 38): [24, 28, 35, 30],
    (25, 39): [10, 37, 36, 5],

    # Row 26: Quantity of Substance (Eşzamanlı Ajan Sayısı)
    (26, 9): [35, 29, 34, 28],
    (26, 22): [7, 18, 25],
    (26, 25): [35, 38, 18, 16],
    (26, 27): [18, 3, 28, 40],
    (26, 31): [3, 35, 40, 39],
    (26, 35): [15, 3, 29],
    (26, 36): [3, 13, 27, 10],
    (26, 39): [13, 29, 3, 27],

    # Row 27: Reliability (Güvenilirlik / Çakışmasızlık)
    (27, 9): [21, 35, 11, 28],
    (27, 19): [21, 11, 27, 19],
    (27, 22): [10, 11, 35],
    (27, 24): [10, 28],
    (27, 25): [10, 30, 4],
    (27, 26): [21, 28, 40, 3],
    (27, 31): [35, 2, 40, 26],
    (27, 35): [13, 35, 8, 24],
    (27, 36): [13, 35, 1],
    (27, 37): [27, 40, 28],
    (27, 38): [11, 13, 27],
    (27, 39): [1, 35, 29, 38],

    # Row 28: Measurement Accuracy (Risk / Maliyet Tahmin Doğruluğu)
    (28, 9): [28, 13, 32, 24],
    (28, 22): [26, 32, 27],
    (28, 25): [24, 34, 28, 32],
    (28, 27): [5, 11, 1, 23],
    (28, 31): [3, 33, 39, 10],
    (28, 35): [13, 35, 2],
    (28, 36): [27, 35, 10, 34],
    (28, 38): [28, 2, 10, 34],
    (28, 39): [10, 34, 28, 32],

    # Row 31: Object-Generated Harmful Factors (Regresyon & Yan Etki)
    (31, 9): [35, 28, 3, 23],
    (31, 22): [21, 35, 2, 22],
    (31, 25): [1, 22],
    (31, 27): [24, 2, 40, 39],
    (31, 35): [35, 1, 22, 39],
    (31, 36): [19, 1, 31],
    (31, 38): [2],
    (31, 39): [22, 35, 18, 39],

    # Row 33: Ease of Operation (HITL Kullanım Kolaylığı)
    (33, 9): [18, 13, 34],
    (33, 22): [2, 19, 13],
    (33, 25): [4, 28, 10, 34],
    (33, 27): [17, 27, 8, 40],
    (33, 31): [32, 26, 12, 17],
    (33, 35): [15, 34, 1, 16],
    (33, 36): [32, 26, 12, 17],
    (33, 38): [1, 34, 12, 3],
    (33, 39): [15, 1, 28],

    # Row 35: Adaptability or Versatility (Model / Ajan Yönlendirme Esnekliği)
    (35, 9): [35, 10, 14],
    (35, 19): [19, 35, 29, 13],
    (35, 22): [18, 15, 1],
    (35, 24): [26, 28, 32, 10],
    (35, 25): [35, 28],
    (35, 26): [3, 35, 15],
    (35, 27): [35, 13, 8, 24],
    (35, 28): [35, 5, 1, 10],
    (35, 31): [2, 35, 24, 40],
    (35, 36): [15, 29, 37, 28],
    (35, 37): [1],
    (35, 38): [27, 34, 35],
    (35, 39): [35, 28, 6, 37],

    # Row 36: Device Complexity (Orkestrasyon Karmaşıklığı)
    (36, 9): [34, 10, 28],
    (36, 22): [10, 35, 13, 2],
    (36, 25): [6, 29],
    (36, 27): [13, 35, 1],
    (36, 31): [19, 1],
    (36, 35): [29, 15, 28, 37],
    (36, 38): [15, 1, 24],
    (36, 39): [12, 17, 28],

    # Row 37: Difficulty of Detecting and Measuring (Semantik Çakışma Tespiti)
    (37, 9): [3, 4, 16, 35],
    (37, 22): [35, 3, 15, 19],
    (37, 25): [18, 28, 32, 9],
    (37, 27): [27, 40, 28, 8],
    (37, 31): [2, 21],
    (37, 35): [1, 15],
    (37, 36): [15, 10, 37, 28],
    (37, 38): [34, 21],
    (37, 39): [35, 18],

    # Row 38: Extent of Automation (Otonom Ajan Derinliği)
    (38, 9): [28, 10],
    (38, 19): [2, 32, 13],
    (38, 22): [23, 28],
    (38, 24): [35, 33],
    (38, 25): [24, 28, 35, 30],
    (38, 26): [35, 13],
    (38, 27): [11, 27, 32],
    (38, 28): [28, 26, 10, 34],
    (38, 31): [2],
    (38, 33): [1, 12, 34, 3],
    (38, 35): [27, 4, 1, 35],
    (38, 36): [15, 24, 10],
    (38, 37): [34, 27, 25],
    (38, 39): [5, 12, 35, 26],

    # Row 39: Productivity (Birim Maliyet Başına Güvenli Görev Verimliliği)
    (39, 9): [10, 35, 19, 38],
    (39, 13): [35, 3, 22, 39],
    (39, 15): [35, 10, 2, 18],
    (39, 19): [35, 10, 38, 19],
    (39, 22): [28, 10, 29, 35],
    (39, 23): [28, 10, 35, 23],
    (39, 24): [13, 15, 23],
    (39, 25): [10, 37, 36, 5],
    (39, 26): [35, 38],
    (39, 27): [1, 24, 10, 35],
    (39, 28): [1, 10, 34, 28],
    (39, 29): [18, 10, 32, 1],
    (39, 30): [22, 35, 13, 24],
    (39, 31): [2, 24, 35, 39],
    (39, 32): [35, 28, 2, 24],
    (39, 33): [1, 28, 7, 10],
    (39, 34): [1, 32, 10, 25],
    (39, 35): [1, 35, 28, 37],
    (39, 36): [12, 17, 28, 24],
    (39, 37): [35, 18, 27, 2],
    (39, 38): [5, 12, 35, 26],
}


# Mapping between Jev choice option keys and Altshuller parameter IDs
JEV_IMPROVING_OPTION_TO_PARAM: dict[str, int] = {
    "param_9_parallel_speed": 9,
    "param_39_task_productivity": 39,
    "param_38_agent_autonomy": 38,
    "param_35_routing_adaptability": 35,
}

JEV_WORSENING_OPTION_TO_PARAM: dict[str, int] = {
    "param_27_merge_reliability": 27,
    "param_22_token_budget_loss": 22,
    "param_36_orchestration_complexity": 36,
    "param_31_regression_harm": 31,
}


@dataclass(frozen=True)
class PatentSearchSeed:
    """Phase 2 contract for live patent scanning (Lens.org / EPO / Google Patents)."""

    principle_id: int
    principle_name: str
    boolean_query: str
    cpc_hints: list[str]
    target_sources: list[str]


class PatentScannerHook(Protocol):
    """Phase 2 integration hook for live patent MCP/API adapters."""

    def scan(self, seeds: list[PatentSearchSeed]) -> dict[str, Any]:
        ...


class Phase1PatentStubHook:
    """Phase 1 clean stub: returns query seeds without external network calls."""

    def scan(self, seeds: list[PatentSearchSeed]) -> dict[str, Any]:
        return {
            "status": "PHASE_2_HOOK_READY",
            "live_scan_executed": False,
            "target_providers": ["lens.org", "epo_ops", "google_patents"],
            "query_seeds": [asdict(s) for s in seeds],
        }


def build_patent_query_seeds(
    improving_id: int,
    worsening_id: int,
    principle_ids: list[int],
    context_tags: list[str] | None = None,
) -> list[PatentSearchSeed]:
    """Deterministically generate structured patent search seeds for Phase 2."""
    domain_anchor = '("multi-agent" OR "concurrent software" OR "distributed version control")'
    extra = ""
    if context_tags:
        clean_tags = [t.strip() for t in context_tags if t.strip()]
        if clean_tags:
            tag_expr = " OR ".join(f'"{t}"' for t in clean_tags[:3])
            extra = f" AND ({tag_expr})"

    cpc_hints = ["G06F8/71", "G06F9/52", "G06F9/50"]
    if worsening_id in (22, 19):
        cpc_hints.append("G06N3/04")
    if improving_id in (9, 39) or worsening_id in (27, 31):
        cpc_hints.append("H04L67/10")

    seeds: list[PatentSearchSeed] = []
    for pid in principle_ids:
        principle = INVENTIVE_PRINCIPLES[pid]
        kw_expr = " OR ".join(f'"{kw}"' for kw in principle["patent_keywords"])
        query = f"{domain_anchor} AND ({kw_expr}){extra}"
        seeds.append(
            PatentSearchSeed(
                principle_id=pid,
                principle_name=f"#{pid} {principle['en']} ({principle['tr']})",
                boolean_query=query,
                cpc_hints=list(dict.fromkeys(cpc_hints)),
                target_sources=["lens.org", "epo_ops", "google_patents"],
            )
        )
    return seeds


def resolve_contradiction(
    improving_id: int,
    worsening_id: int,
    context_tags: list[str] | None = None,
    patent_hook: PatentScannerHook | None = None,
) -> dict[str, Any]:
    """Deterministically resolve an Altshuller 39x39 contradiction pair.

    Never lets an LLM invent TRIZ principles; performs exact table lookup.
    """
    if improving_id not in TRIZ_PARAMETERS:
        raise ValueError(f"Invalid improving TRIZ parameter ID: {improving_id}")
    if worsening_id not in TRIZ_PARAMETERS:
        raise ValueError(f"Invalid worsening TRIZ parameter ID: {worsening_id}")
    if improving_id == worsening_id:
        raise ValueError("Improving and worsening TRIZ parameters must differ.")

    principle_ids = CONTRADICTION_MATRIX.get((improving_id, worsening_id))
    lookup_mode = "EXACT_ALTSHULLER_39X39"
    if not principle_ids:
        # Authentic symmetric fallback check or deterministic empty-cell handling
        reverse_ids = CONTRADICTION_MATRIX.get((worsening_id, improving_id))
        if reverse_ids:
            principle_ids = reverse_ids
            lookup_mode = "SYMMETRIC_ALTSHULLER_39X39"
        else:
            return {
                "lookup_mode": "ALTSHULLER_EMPTY_CELL",
                "improving": {"id": improving_id, **TRIZ_PARAMETERS[improving_id]},
                "worsening": {"id": worsening_id, **TRIZ_PARAMETERS[worsening_id]},
                "principles": [],
                "patent_hook_result": None,
            }

    principles_payload = []
    for pid in principle_ids:
        p = INVENTIVE_PRINCIPLES[pid]
        principles_payload.append(
            {
                "id": pid,
                "name_en": p["en"],
                "name_tr": p["tr"],
                "architectural_action": p["action"],
                "patent_keywords": p["patent_keywords"],
            }
        )

    seeds = build_patent_query_seeds(
        improving_id=improving_id,
        worsening_id=worsening_id,
        principle_ids=principle_ids,
        context_tags=context_tags,
    )
    hook = patent_hook or Phase1PatentStubHook()
    patent_result = hook.scan(seeds)

    return {
        "lookup_mode": lookup_mode,
        "matrix_cell": [improving_id, worsening_id],
        "improving": {"id": improving_id, **TRIZ_PARAMETERS[improving_id]},
        "worsening": {"id": worsening_id, **TRIZ_PARAMETERS[worsening_id]},
        "principles": principles_payload,
        "patent_hook_result": patent_result,
    }

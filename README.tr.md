# Idle Miner Controller

**XMRig yalnızca makineniz boşta olduğunda çalışsın.** Bu isteğe bağlı ve hafif denetleyici, masaüstünde kullanıcı etkinliği başlayınca veya sunucu yoğunlaşınca madenciliği duraklatır.

[![Windows](https://img.shields.io/badge/Windows-destekleniyor-357EC7?logo=windows&logoColor=white)](#platform-desteği) [![Linux](https://img.shields.io/badge/Linux-destekleniyor-FCC624?logo=linux&logoColor=111111)](#platform-desteği) [![macOS](https://img.shields.io/badge/macOS-destekleniyor-8A8A8A?logo=apple&logoColor=white)](#platform-desteği) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/) [![MIT Lisansı](https://img.shields.io/badge/Lisans-MIT-39A675.svg)](LICENSE)

**Diller:** [English](README.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md)

![Animasyonlu genel bakış: boşta, düşük yükte mining, kullanıcı geri döner, miner duraklatılır](docs/idle-flow.gif)

## Platform desteği

| İşletim sistemi | Masaüstü etkinlik modu | Ekransız sunucu modu |
| --- | --- | --- |
| **Windows** | Desteklenir — klavye/fare etkinliği XMRig'i duraklatır | Desteklenir — CPU yükü mining'i kontrol eder |
| **macOS** | Desteklenir — Quartz girişleri izler; MacBook pildeyken duraklatır | CPU tabanlı sunucu modu uygulanmadı |
| **Linux** | **X11** ve `xprintidle` ile desteklenir; Wayland uygulanmadı | Desteklenir — CPU yükü ve isteğe bağlı müşteri işi sinyali |

Sunucu modu özellikle Ubuntu ve Debian makineleri için uygundur. Yalnızca CPU kullanımını izlemek, uygulama kuyruğunda müşteri işi olup olmadığını göstermez; bunun için isteğe bağlı yoğunluk uç noktasını kullanın.

## Neler yapar?

- Yerel bir XMRig alt sürecini başlatıp durdurur; miner'ı indirmez veya kurmaz.
- Masaüstünde belirlenen boşta süresini bekler; sunucuda CPU ve isteğe bağlı iş sinyallerini izler.
- Ayarlanan CPU yüzdesini XMRig thread sınırına çevirir ve en düşük süreç önceliğini ister.
- Güvenli şekilde kapalı kalır: etkinlik/CPU ölçümü alınamazsa veya yoğunluk yanıtı geçersizse mining başlamaz.
- Denetimi yerel tutar. OpenRouter özetleri isteğe bağlıdır ve mining kararlarını vermez.

Bu yazılım kaynak kullanımını kontrol eder; kârlılık aracı değildir. Yalnızca size ait veya kullanma izniniz olan makinelerde çalıştırın. Müşteri sözleşmelerinizin ve barındırma sağlayıcınızın mining'e izin verdiğinden emin olun.

## Gereksinimler

- Python **3.10 veya üzeri**.
- Ayrı olarak kurulmuş bir XMRig ikilisi. İlk kurulum sihirbazı havuz ve cüzdan bilgilerinizle XMRig JSON yapılandırmasını oluşturur.
- Linux masaüstü modu: X11 oturumu ve `xprintidle` (örneğin `sudo apt install xprintidle`). Ekransız Linux için `server` modunu kullanın. Wayland masaüstünde boşta süresi algılanmaz.
- macOS masaüstü modu yerleşik Core Graphics/Quartz API'sini kullanır; ek Python paketi gerekmez.

## Hızlı başlangıç

1. XMRig'i [resmi sürümlerden](https://github.com/xmrig/xmrig/releases) indirin veya [resmi kaynak kodundan](https://github.com/xmrig/xmrig) derleyin. Bu proje XMRig'i içermez.
2. Depo dizininde denetleyiciyi kurup çalıştırın. `config.json` yoksa ilk kurulum sihirbazı otomatik açılır, yerel dosyaları oluşturup çıkar. Dosyaları gözden geçirdikten sonra izlemeyi başlatmak için komutu bir kez daha çalıştırın:

   **macOS / Linux**

   ```sh
   python3 -m pip install .
   python3 -m idle_miner_controller
   ```

   **Windows**

   ```powershell
   py -m pip install .
   py -m idle_miner_controller
   ```

Sihirbaz çalışma modunu, XMRig ikilisinin yolunu, XMR cüzdan adresini, havuz adresini ve TLS tercihini sorar. Sunucu modunda isteğe bağlı müşteri işi uç noktası da girilebilir. OpenRouter API anahtarını gizli terminal girişiyle alır; AI özetlerini atlamak için Enter'a basın. Denetleyici ve miner yapılandırmaları yerel olarak oluşturulur; macOS/Linux'ta cüzdan ve API anahtarı dosyalarına yalnızca kendi kullanıcınız erişebilir. API anahtarı yerel dosyada şifrelenmeden saklanır; Windows'ta klasörün erişim izinlerini devralır. Denetleyiciyi başlatmadan önce girdileri ve dosyaları gözden geçirin.

Mining başlangıçta kapalıdır. Kurulumdan sonra denetleyici, son kullanıcı girdisinden itibaren `idle_after_seconds` süresini bekler. Sunucu modunda CPU kullanımı belirlenen süre boyunca yeniden başlatma eşiğinin altında kalmalıdır; `busy_url` ayarlanmışsa uç nokta da mining'in güvenli olduğunu bildirmelidir. Yeniden yapılandırmak için macOS/Linux'ta `python3 -m idle_miner_controller --setup`, Windows'ta `py -m idle_miner_controller --setup` kullanın. Özel yapılandırma dosyası için `--config <yol>` ekleyin.

## İlk kurulum ekranları

Aşağıdaki görseller sihirbazın mevcut İngilizce sorularını gösterir. Cüzdan, havuz ve model değerleri örnektir; API anahtarı yazılırken ekranda görünmez.

![XMRig yolu, cüzdan, havuz, TLS ve CPU sınırı için masaüstü kurulumu soruları](docs/setup-screen-desktop.png)

![İsteğe bağlı müşteri işi uç noktası dahil Linux sunucu kurulumu soruları](docs/setup-screen-server.png)

![Önce ücretsiz OpenRouter modeli ve açık izinle ücretli yedek kurulumu](docs/setup-screen-openrouter.png)

## Modlar ve kaynak sınırları

### Masaüstü modu

`"mode": "desktop"` olarak ayarlayın. Windows işletim sisteminin son giriş zamanını, macOS Quartz giriş boşta süresini, Linux ise `xprintidle` üzerinden X11 boşta süresini okur. Klavye veya fare etkinliği, sonraki kontrolde XMRig'i duraklatır. Yeniden başlamadan önce beklenecek süreyi `idle_after_seconds` belirler.

### Linux sunucu modu

`"mode": "server"` olarak ayarlayın. CPU kullanımı `pause_above_cpu_percent` değerine ulaştığında mining durur. CPU kullanımı `resume_below_cpu_percent` değerinde veya altında `resume_after_seconds` boyunca kalmalı; yapılandırılmışsa güvenilir yoğunluk uç noktası da müşteri işi olmadığını bildirmelidir.

Uç nokta örneğin şu yanıtı döndürebilir:

```json
{"safe_to_mine": false}
```

Yalnızca müşteri işleri ve kuyrukta bekleyen istekler tamamlandığında `true` döndürün. Uç noktayı yalnızca yerel makineden veya güvenilir bir ağdan erişilebilir tutun. Zaman aşımı, bozuk yanıt ya da boolean alanın eksikliği miner'ı durdurur. `busy_url` verilmezse yalnızca CPU yükü değerlendirilir.

### `%15` ayarı ne anlama geliyor?

`cpu_threads_hint_percent`, mantıksal işlemci sayısı × yüzde hesabıyla XMRig thread sayısına dönüştürülür; sonuç aşağı yuvarlanır ve en az bir thread olur. 8 thread'li bir makinede **%15, bir thread (yaklaşık %12,5)** demektir. Thread sayısı kesikli olduğundan bu, işletim sistemi tarafından uygulanan kesin bir CPU kotası değildir. Kesin sınır gerekiyorsa işletim sisteminizin CPU limitlerini kullanın.

macOS'ta XMRig'e pil seçeneği de iletilir; MacBook pil gücüne geçtiğinde mining duraklatılır.

## İsteğe bağlı OpenRouter özetleri

İlk kurulumda [OpenRouter API anahtarını](https://openrouter.ai/settings/keys) girerek özetleri etkinleştirin veya atlamak için Enter'a basın. `OPENROUTER_API_KEY` ortam değişkeni ayarlanmışsa anahtar oradan okunur; yoksa sihirbaz anahtarı `config.json` dışında ayrı bir yerel gizli dosyaya kaydeder. macOS/Linux'ta dosya izinleri `0600` yapılır; Windows'ta klasörün izinlerini devralır. İstekler [OpenRouter Chat Completions API](https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request) üzerinden gönderilir.

Varsayılan model [`openrouter/free`](https://openrouter.ai/openrouter/free) olur; bu, fiyatı sıfır olan ve hız sınırı bulunan bir ücretsiz model yönlendiricisidir. Kurulumda izin verirseniz sihirbaz ücretli bir modeli yedek olarak ekleyebilir. OpenRouter modelleri sırayla dener; ücretsiz yol hata verdikten sonra isteğe yanıtı ücretli model verirse ücret yansıyabilir. Sihirbaz bu maliyet olasılığını belirtir ve açık onay ister; onay verilmezse yalnızca ücretsiz yol kullanılır. Ücretli yedek açarsanız [API anahtarınıza harcama sınırı](https://openrouter.ai/settings/keys) koyun. `openrouter.fallback_model` alanını elle de ayarlayabilirsiniz. AI özetleri isteğe bağlıdır.

Mining durum değişikliklerinde küçük ve izin verilen alanlardan oluşan bir özet gönderilebilir: mod, durum, neden ve ilgili genel CPU/boşta/yoğunluk değerleri. Havuz adresi, cüzdan adresi, dosya yolları veya makine adı gönderilmez. OpenRouter kısa bir özeti log'a yazar; bu yanıt XMRig'i başlatamaz veya durduramaz. İstekler arka planda ve sınırlı sıklıkta gönderilir; API hataları miner denetimini etkilemez. Durum verilerinin OpenRouter'a ve seçilen model sağlayıcısına gitmesini istemiyorsanız özelliği kapalı bırakın. Ücretli model seçmeden önce fiyatı kontrol edin; `openrouter/free` yalnızca örnek ayardır.

systemd için sihirbazın oluşturduğu yerel gizli dosyayı kullanın veya `OPENROUTER_API_KEY` değerini erişimi kısıtlanmış bir ortam dosyasında saklayın. Masaüstünde ortam değişkenini kullanmayı tercih ederseniz denetleyiciyi çalıştıran kullanıcı için tanımlayın.

## Yapılandırma ve servis kurulumu

Ayarların tamamı `config.example.json` dosyasında açıklanır. Yollar mutlak olabilir veya yapılandırma dosyasının konumuna göre çözümlenir. Temel ayarlar:

| Ayar | Görevi |
| --- | --- |
| `idle_after_seconds` | XMRig başlamadan önce masaüstünde beklenecek sessiz süre |
| `cpu_threads_hint_percent` | XMRig thread sayısını hesaplamak için kullanılan yüzde |
| `server.pause_above_cpu_percent` | Mining'i durduran CPU eşiği |
| `server.resume_below_cpu_percent` | Yeniden başlamak için gereken düşük CPU eşiği |
| `server.resume_after_seconds` | Yeniden başlatmadan önce gereken düşük yük süresi |
| `server.busy_url` | İsteğe bağlı müşteri işi güvenlik sinyali uç noktası |
| `openrouter.enabled` | İsteğe bağlı AI durum özetleri; yalnızca sihirbaz API anahtarı alırsa açılır |
| `openrouter.fallback_model` | Sihirbazda açık onay verilirse ayarlanan ücretli yedek model |
| `openrouter.api_key_file` | Yerel gizli dosya yolu; ortam değişkeni önceliklidir |

Linux'ta servisi etkinleştirmeden önce sihirbazı etkileşimli olarak bir kez çalıştırın; ardından ayrı, yetkisiz bir hesap kullanın. Örnek systemd birimi [`contrib/systemd/idle-miner-controller.service`](contrib/systemd/idle-miner-controller.service) içindedir; yolları ve log dizinini sunucunuza göre ayarlayın. `KillMode=control-group`, systemd servisi durdurduğunda XMRig'i de kapatır. Denetleyicinin root yetkisine ihtiyacı yoktur.

Windows'ta Görev Zamanlayıcı'yı XMRig yapılandırmasına sahip hesapla çalıştırın. Windows Job Object, miner sürecinin ömrünü denetleyici sürecine bağlar.

## Üst projeler ve entegrasyonlar

Bu depo **bir orkestrasyon katmanıdır**; miner'ın fork'u veya kopyasını içermez.

| Proje / API | Denetleyicinin kullanımı |
| --- | --- |
| [XMRig](https://github.com/xmrig/xmrig) | Bu denetleyicinin yapılandırıp başlatıp durdurduğu harici miner süreci. Resmi XMRig sürümleri Windows, Linux ve macOS için sunulur. |
| [OpenRouter](https://openrouter.ai/) | İsteğe bağlı durum özeti API'si; mining kontrol politikasının parçası değildir. |
| Windows Win32 / macOS Core Graphics / Linux X11 | Masaüstü modundaki işletim sistemi veya sistem etkinlik sinyalleri. |
| [`xprintidle`](https://github.com/g0hl1n/xprintidle) | Linux masaüstünde X11 boşta süresini okur. |

Bu depodaki **MIT lisansı yalnızca denetleyici kodu için geçerlidir**. XMRig ayrı bir [GPL-3.0 projesidir](https://github.com/xmrig/xmrig/blob/master/LICENSE) ve kendi lisans/dağıtım koşulları vardır. XMRig'i bu koşullara uygun biçimde ayrıca edinin ve dağıtın.

## Kaynaktan derleme

Denetleyici, çalışma zamanı Python bağımlılığı olmayan saf bir Python paketidir:

```sh
python3 -m compileall -q src
python3 -m pip install build
python3 -m build
```

Wheel ve kaynak arşivi `dist/` dizinine yazılır.

## Lisans

Bu denetleyici [MIT Lisansı](LICENSE) ile yayımlanır.

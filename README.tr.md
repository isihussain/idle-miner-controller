# Idle Miner Controller

XMRig'i yalnızca makine boşta olduğunda çalıştıran, açık kaynaklı bir kontrol servisi.

- Windows masaüstünde klavye veya fare etkinliği madenciliği durdurur; belirlenen süre boyunca giriş olmazsa yeniden başlatır.
- Linux X11 masaüstünde `xprintidle` ile giriş etkinliğini izler.
- Ubuntu/Debian sunucuda CPU kullanımını ve isteğe bağlı uygulama yoğunluğu uç noktasını izler.

Denetleyici yerel XMRig sürecini başlatıp durdurur. XMRig'i kurmaz, süreci gizlemez veya güvenlik ayarlarını değiştirmez. İsteğe bağlı OpenRouter özetleri açılmadığı sürece telemetri göndermez. Yalnızca size ait veya madencilik için açıkça izinli sistemlerde kullanın; etkilenen müşterilere kaynak kullanımını bildirin.

## CPU bütçesi

Varsayılan `15`, XMRig'e `--cpu-max-threads-hint=15` olarak iletilir. Bu, otomatik iş parçacığı seçimi için bir ipucudur; kesin CPU kotası değildir. Gerçek kullanım işlemci çekirdeklerine ve XMRig ayarlarına göre değişebilir. Bu ipucunun geçerli olması için XMRig yapılandırmasında algoritmaya özel açık thread profilleri bulunmamalıdır. Denetleyici ayrıca XMRig'in en düşük işlem önceliğini kullanmasını ister.

## Gereksinimler

- Python 3.10 veya üstü; ek Python paketi gerekmez.
- Resmi XMRig ikilisi ve kendi havuz/cüzdan ayarlarınızı içeren geçerli bir XMRig yapılandırması.
- Linux masaüstü modu için X11 ve `xprintidle`. Başsız Ubuntu/Debian sunucularda `server` modu kullanılmalıdır. Wayland için genel idle algılama desteği yoktur.

## Kurulum

1. XMRig'i resmi sürümden kurun veya kaynak koddan derleyin: <https://github.com/xmrig/xmrig>.
2. `xmrig-config.example.json` dosyasını `xmrig-config.json` olarak kopyalayın; havuz ve cüzdan yer tutucularını değiştirin. Dosyayı yalnızca denetleyiciyi çalıştıran kullanıcı okuyabilsin.
3. `config.example.json` dosyasını `config.json` olarak kopyalayıp `xmrig.executable` ve `xmrig.config` yollarını ayarlayın.
4. Denetleyiciyi kurup önce terminalden çalıştırın:

   ```sh
   python -m pip install .
   idle-miner-controller --config config.json
   ```

Windows'ta gerekirse `python` yerine `py` kullanın.

Denetleyici başlangıçta madenciliği kapalı tutar. Masaüstü modunda yalnızca belirlenen idle süresinden sonra XMRig'i başlatır. Sunucu modunda CPU kullanımı belirlenen süreden fazla düşük kalmadan başlatmaz. Ölçüm veya yoğunluk yanıtı alınamazsa sunucuyu meşgul kabul eder.

## Modlar

### Masaüstü

`mode` değerini `desktop` yapın. Windows işletim sisteminin son giriş zamanını, Linux ise mevcut X11 oturumunda `xprintidle` komutunu kullanır. Yeni giriş sonraki kontrolde madenciliği durdurur; `idle_after_seconds` ayarı sürekli aç/kapat döngüsünü önler.

### Linux sunucu

`mode` değerini `server` yapın. CPU kullanımı `pause_above_cpu_percent` değerine ulaşırsa veya isteğe bağlı `busy_url` aktif müşteri işi bildirirse madencilik durur. CPU kullanımı `resume_below_cpu_percent` altına inip uç nokta `safe_to_mine: true` bildirdikten sonra `resume_after_seconds` boyunca bekleyince yeniden başlar.

`busy_url` verilmezse yalnızca CPU kullanımı değerlendirilir. CPU ölçümü, müşteri uygulamasında aktif istek olmadığını kanıtlamaz. Müşteri işlerine duyarlı kontrol için uygulamanızın yerel bir uç noktada aşağıdaki gibi yanıt vermesini sağlayın:

```json
{"safe_to_mine": false}
```

Uç nokta yalnızca aktif müşteri işi ve kuyruk olmadığında `true` döndürmelidir. Zaman aşımı, geçersiz JSON veya boolean alanın eksikliği halinde madencilik kapalı kalır.

## İsteğe bağlı OpenRouter özetleri

`config.json` içinde `openrouter.enabled` değerini `true` yapıp model seçin. API anahtarı, `openrouter.api_key_env` ile belirtilen ortam değişkeninden (varsayılan `OPENROUTER_API_KEY`) okunur. Anahtar yapılandırma dosyasına yazılmaz ve GitHub'a gönderilmez. OpenRouter istekleri arka planda ve aralıklı çalışır; anahtar eksikliği veya API hatası miner kontrolünü geciktirmez ya da değiştirmez.

AI'ya yalnızca madencilik başlayıp durduğunda küçük bir durum özeti gönderilir: mod, geçiş nedeni ve ilgili CPU, idle süresi veya `safe_to_mine` boolean değeri. Havuz adresi, cüzdan, dosya yolu ve makine adı gönderilmez. AI kısa bir durumu log'a yazar; madenciliği başlatma/durdurma kararında kullanılmaz. Özellik açıkken bu özet OpenRouter'a, seçilen model sağlayıcısına yönlendirilmek üzere gönderilir. Telemetri göndermek istemiyorsanız `enabled` değerini kapalı bırakın. Ücretli model seçmeden önce fiyatı kontrol edin; `openrouter/free` yalnızca örnek model ayarıdır.

systemd kullanırken `OPENROUTER_API_KEY=...` değerini `/etc/idle-miner-controller/secrets.env` içine koyup dosya erişimini yöneticiyle sınırlayın. Örnek servis dosyası bu ortam dosyasını yükler. Masaüstünde ortam değişkenini denetleyiciyi çalıştıran kullanıcı için ayarlayın.

## Yapılandırma

Ayrıntılar için `config.example.json` dosyasına bakın. Yollar mutlak olabilir veya yapılandırma dosyasına göre çözümlenir.

- `idle_after_seconds`: masaüstünde madenciliğin başlaması için beklenecek girişsiz süre.
- `cpu_threads_hint_percent`: XMRig'in yaklaşık otomatik thread ipucu; kesin kota değildir.
- `server.pause_above_cpu_percent`: bu CPU kullanımının üstünde madenciliği hemen durdurur.
- `server.resume_below_cpu_percent`: yeniden başlamadan önce aşılması gereken daha düşük eşik.
- `server.resume_after_seconds`: sunucunun boşta kalması gereken süre.
- `server.busy_url`: isteğe bağlı yerel müşteri işi sinyali.
- `openrouter.enabled`: isteğe bağlı AI durum özetlerini açar; varsayılan kapalıdır.
- `openrouter.model`: OpenRouter model adı.
- `openrouter.min_interval_seconds`: AI istekleri arasındaki en kısa süre.

## Servis olarak çalıştırma

Linux'ta ayrı, yetkisiz bir kullanıcıyla systemd üzerinden çalıştırın; örnek birim `contrib/systemd/idle-miner-controller.service` içindedir. Bu birimi kullanırken `xmrig.log` yolunu `/var/log/idle-miner-controller/xmrig.log` yapın. `KillMode=control-group`, servis durduğunda XMRig'in de kapanmasını sağlar. Denetleyicinin root yetkisi gerekmez. Windows'ta Görev Zamanlayıcı'yı XMRig yapılandırmasının sahibi olan kullanıcıyla başlatın. Denetleyici, beklenmedik çıkışta miner'ın kapanması için Windows Job Object kullanır.

Madenciliği müşteri kapasitesinde yalnızca sözleşmeleriniz ve barındırma sağlayıcınız izin veriyorsa çalıştırın.

## Sınırlamalar

- Masaüstü giriş algılama Windows ve Linux X11 içindir. Wayland ve macOS şu an desteklenmiyor.
- Sunucu modu CPU kullanımı ve isteğe bağlı yoğunluk uç noktasını kullanır; uygulama içini kendi başına incelemez.
- `%15` ayarı yaklaşık XMRig thread ipucudur. Kesin kota için işletim sisteminin CPU kota özelliğini kullanın.

## Lisans

Bu denetleyici MIT lisanslıdır. XMRig ayrı bir projedir ve kendi lisans/dağıtım koşullarına sahiptir.

# remna-chr

Ansible-плейбук: установка RouterOS CHR на VPS с Ubuntu или Debian и
последующая настройка через REST API — WireGuard-туннель Cloudflare WARP,
контейнеры Remnawave Node и Caddy, policy routing, address-list'ы и правила
firewall.

Системный диск VPS перезаписывается образом CHR полностью. Запуск требует
параметра `confirm_dd=YES`.

## Этапы

1. **Ubuntu → CHR.** Подключение к VPS по SSH, определение единственного диска
   с `/` и активного IPv4-маршрута, загрузка закреплённого образа CHR, сверка
   SHA-256, копирование образа в tmpfs. В раздел образа записывается
   `autorun.scr` с адресацией, учётными записями, правилами firewall и REST
   HTTPS. Образ записывается на диск, VPS перезагружается в CHR.
2. **Настройка через REST.** Ожидание REST API CHR, затем JSON-запросы:
   лицензия, WARP, сеть и образы контейнеров, Caddyfile, dst-nat,
   address-list'ы, mangle, raw, scheduler'ы.

Подробно — в [`docs/bootstrap-design.md`](docs/bootstrap-design.md).

## Требования

**VPS:** Ubuntu или Debian, один диск с корневой файловой системой, IPv4 с
маршрутом по умолчанию (при нескольких сетевых картах WAN-ом становится та, на
которой `target_ipv4`, остальные на CHR не настраиваются), SSH под `root` или пользователем с `sudo`, свободная
память не меньше размера образа плюс 100 МБ (около 230 МБ).

**Управляющая машина** или [Semaphore](https://semaphoreui.com/):
`ansible-core`, Python 3 с модулем `bcrypt`, `ssh-keygen`, доступ к VPS по SSH
и к CHR по REST-порту. Внешние коллекции Ansible не используются.

**Учётная запись MikroTik** для `/system license renew`.

## Запуск

### Командная строка

```
cp vars/deploy.example.yml vars/deploy.yml
ansible-vault encrypt vars/deploy.yml
ansible-playbook playbooks/deploy_chr.yml -e @vars/deploy.yml --ask-vault-pass
```

`vars/*.yml`, кроме примера, исключён из Git.

### Semaphore

Шаблон типа **Ansible Playbook**: playbook `playbooks/deploy_chr.yml`,
inventory `inventory/controller.yml`. Параметры передаются через Survey,
пароли и ключи — полями типа **Secret**. Key Store не требуется.

## Параметры

| Переменная | По умолчанию | Описание |
| --- | --- | --- |
| `confirm_dd` | `NO` | `YES` разрешает запись образа на диск. |
| `target_ipv4` | — | Публичный IPv4 VPS. |
| `target_ssh_user` | `root` | Пользователь SSH. |
| `target_ssh_password` | — | Пароль SSH; альтернатива — `target_ssh_private_key`. |
| `target_ssh_private_key` | — | Незашифрованный приватный ключ SSH целиком. |
| `target_sudo_password` | — | Пароль `sudo` для пользователя, отличного от `root`. |
| `routeros_admin_password` | — | Пароль пользователя `admin`. |
| `routeros_rest_user` | `ansible` | Пользователь REST API. |
| `routeros_rest_password` | — | Пароль пользователя REST API. |
| `routeros_rest_port` | `8730` | Порт `www-ssl`. |
| `routeros_identity` | `chr-<IP>` | Common Name сертификата `www-ssl`. |
| `controller_egress_cidr` | — | Публичный адрес управляющей машины, обычно `/32`. |
| `management_allow` | — | IPv4, CIDR или FQDN через запятую, добавляемые в `WhiteList`. |
| `extra_ipv4` | — | Дополнительные IPv4 через запятую, которые провайдер маршрутизирует на VPS, но не настраивает в Linux (например, Floating IP Hetzner). Добавляются на WAN CHR как `/32`. |
| `mikrotik_account` | — | Учётная запись MikroTik. |
| `mikrotik_password` | — | Пароль учётной записи MikroTik. |
| `chr_license_level` | `p-unlimited` | `free`, `p1`, `p10` или `p-unlimited`. |
| `node_region` | `EU` | `EU` или `RU`, определяет набор правил mangle. |
| `node_domain` | — | FQDN для Caddyfile или wildcard `*.example.com`. Схема, путь, порт, пробелы и точка в конце отбрасываются, кириллический домен переводится в punycode. |
| `cloudflare_api_token` | — | Токен Cloudflare для DNS-01; обязателен для wildcard. См. «Сертификат Caddy». |
| `acme_email` | — | E-mail для ACME; включает запасной центр ZeroSSL. |
| `caddy_basicauth_user` | — | Пользователь Basic Auth в Caddyfile. |
| `caddy_basicauth_password` | — | Пароль Basic Auth, до 72 байт. |
| `remnanode_secret_key` | пусто | Значение переменной окружения `SECRET_KEY` контейнера Remnawave Node. |
| `remnanode_node_port` | `2222` | `NODE_PORT` контейнера Remnawave Node и порт dst-nat из `WhiteList`; не 22, 443, 8291 и не порт REST. |
| `warp_mtu` | `1420` | MTU интерфейса `wg-warp`, 1280–1500. |
| `warp_bypass_enabled` | `true` | `false` не создаёт scheduler `WG` для скрипта `WG_BYPASS`. |
| `warp_bypass_interval` | `5m` | Интервал scheduler'а `WG`. |
| `chr_version` | `latest` | `latest` — релиз с пометкой Latest в `chr_image_repo`; `long-term` — версия из `NEWESTa7.long-term`; либо версия вида `7.24.5`. |
| `chr_boot_mode` | `auto` | `auto` — UEFI-образ, если на VPS есть `/sys/firmware/efi`, иначе BIOS-образ; `bios` или `uefi` — явный выбор. |
| `chr_swap_enabled` | `true` | `false` отключает создание swap на CHR. |
| `chr_swap_disk_size` | `2150.4MiB` | Размер файлового диска `swapsystem` (ext4). |
| `chr_swap_file_size` | `1945.6MiB` | Размер swap-файла внутри `swapsystem`. |
| `fail_on_skipped_stages` | `true` | `false` — итоговый статус успешный при пропущенных этапах второго этапа. |
| `github_proxy` | `https://gh-proxy.com/` | Префикс для загрузки релиза CHR, если github.com недоступен с VPS: `<префикс>https://github.com/...`. Пусто — без запасного пути. |
| `debug_show_credentials` | `false` | `true` выводит в лог пароль SSH, пароль `sudo` и приватный ключ как есть. |

Источники:

| Переменная | По умолчанию |
| --- | --- |
| `chr_image_repo` | [`Medium1992/chr-container-rose`](https://github.com/Medium1992/chr-container-rose) |
| `chr_release_tag`, `chr_asset_name` | `chr-<версия>-container-rose-advanced`, `chr-<версия>-container-rose.img` |
| `chr_asset_sha256` | пусто — SHA-256 из файла `.sha256` релиза |
| `ip_lists_base_url` | фрагменты address-list'ов из [`MikroTik_IPlist`](https://github.com/Medium1992/MikroTik_IPlist) |
| `remnanode_image` | `ghcr.io/medium1992/remnanode-ros` |
| `caddy_image` | `ghcr.io/medium1992/caddy-tblocker` |

## Конфигурация CHR

- **Сервисы.** SSH, Winbox и `www-ssl` принимают подключения только из
  address-list'а `WhiteList`. Выключены telnet, ftp, www, api, api-ssl,
  reverse-proxy, MAC-server, neighbor discovery, bandwidth-server; IPv6
  отключён. Правила PSD для TCP и UDP
  в `input` добавляют источник в `PortScanners` на сутки, правило `raw`
  отбрасывает трафик из `PortScanners`. Правила DNS для bridge `Remna`
  добавляются перед PSD; оба правила PSD стоят перед последним правилом
  `input`.
- **IPv6 firewall.** Несмотря на отключённый IPv6, ставится штатный набор
  MikroTik `defconf`: address-list `bad_ipv6` и правила `input`/`forward`.
  Последние правила обеих цепочек отбрасывают всё не из interface list'а
  `LAN`, который создаётся пустым: после включения IPv6 снаружи принимаются
  только ICMPv6, traceroute, DHCPv6-PD, IKE/IPsec и ответный трафик, пока
  интерфейс не добавлен в `LAN`.
- **Swap.** Файловый диск `/swapsystem` (слот `swapsystem`,
  `chr_swap_disk_size`), отформатированный в ext4 и смонтированный; внутри —
  файловый диск `/swapsystem/swapfile` (слот `file-swapsystem-swapfile`,
  `chr_swap_file_size`) с `swap=yes`. Создаётся первым этапом настройки через
  REST.
- **WARP.** Интерфейс `wg-warp`, регистрация публичного ключа в API Cloudflare,
  peer, адрес, NAT и таблица маршрутизации `wg-warp`; MTU — `warp_mtu`. При ошибке регистрации
  peer и адрес создаются со стандартными значениями Cloudflare и комментарием
  `warp-auto UNREGISTERED`. Комментарий peer'а оканчивается на `BYPASS`.
- **WG_BYPASS.** Скрипт `routeros/wg_bypass.rsc` обрабатывает peer'ы с
  `BYPASS` в комментарии, если последний handshake старше 3m20s или peer
  выключен: меняет `listen-port` интерфейса на случайный, отправляет на
  endpoint UDP-пакеты из `i1`–`i5` и `Jc` пакетов случайного содержимого через
  `/tool/traffic-generator/inject`, затем снова включает peer. Scheduler `WG`
  запускает его раз в `warp_bypass_interval`.
- **Контейнеры.** Bridge `Remna` (`192.168.243.0/28`), veth-интерфейсы,
  Caddyfile, правила DNS для bridge, dst-nat TCP/443 и TCP/`remnanode_node_port`
  (только из `WhiteList`), контейнеры `remna-node` и `caddy` с
  `privileged=yes` (RouterOS 7.24+). У veth `remna-node` два адреса:
  `192.168.243.3/28` и `192.168.243.4/28`. Контейнеры создаются и
  загружаются без запуска.
- **Caddyfile.** PROXY protocol из `192.168.243.0/28` на `:443` и `:8080`.
  Сайт `https://<node_domain>` с Basic Auth, при `cloudflare_api_token` — с
  `tls { dns cloudflare {env.CF_API_TOKEN} }`. Каталоги `caddy_conf` и
  `caddy_data` смонтированы в `/etc/caddy` и `/data`; `caddy_data` также
  смонтирован в `remna-node` как `/caddy` с `mode=ro,noexec`, сертификаты
  там лежат в `/caddy/caddy/certificates/<центр>/<имя>/`. Сайт
  `http://internal.speedtest:8080`: `/__down?bytes=N` отвечает телом из `N`
  символов `0` (не более 1048576), остальные пути — 404.
- **Policy routing** для трафика с bridge `Remna`. Не маркируются:
  соединения к адресам из `DNS` и `WhiteList`, трафик контейнера `caddy`
  (`192.168.243.2`), трафик к адресам CHR и собственный трафик CHR. Остальные
  новые соединения:
  - `node_region=EU`: с адреса `192.168.243.4` — все в `wg-warp` (правило
    `remna: veth-warp`); с остальных адресов — к `LIST_RU`, `CLOUDFLARE` и
    `GEO_IP_DETECT` в `wg-warp`;
  - `node_region=RU`: с адреса `192.168.243.4` — без маркировки, напрямую
    (правило `remna: direct 192.168.243.4`); с остальных адресов — все в
    `wg-warp`.
- **Raw drop.** Для всего трафика: источник или назначение в `SKIPA_CIDR`,
  назначение в `MAX` и `Telega`, TCP-порты 25, 465, 587. Для трафика с bridge
  `Remna`: назначение в `ABUSE_CINS`, `ABUSE_SPAMHAUS`, `TOR_NODES`. Эти три
  списка обновляются парами `<имя>` и `<имя>_NEXT`, у каждого из пары своё
  постоянное правило.
- **Scheduler'ы:** `ADDRESS_LISTS` раз в сутки, `TOR_NODES` раз в 6 часов,
  `ABUSE_LISTS_ON_BOOT` при каждой загрузке — записи списков динамические.

## Сертификат Caddy

Режим выбирается полями `node_domain` и `cloudflare_api_token`:

| `node_domain` | `cloudflare_api_token` | Как Caddy получает сертификат |
| --- | --- | --- |
| `node.example.com` | пусто | TLS-ALPN-01 на TCP/443 ноды. |
| `node.example.com` | задан | DNS-01 через Cloudflare: порт 443 ноды центру сертификации не нужен (запись за прокси Cloudflare, блокировки). |
| `*.example.com` | задан | Wildcard через DNS-01. Покрывает поддомены одного уровня: `a.example.com`, но не `example.com` и не `a.b.example.com`. |
| `*.example.com` | пусто | Запуск останавливается на проверке. |

Токен создаётся в Cloudflare по шаблону **Edit zone DNS** (`Zone → DNS → Edit`,
`Zone → Zone → Read`) только для нужной зоны. До записи образа на диск
playbook с управляющей машины находит зону токеном и создаёт и сразу удаляет в
ней TXT-запись `_caddy-preflight-…`: неверный токен, чужая зона или
недостаточные права останавливают запуск, пока VPS не тронута. Управляющей
машине нужен доступ к `api.cloudflare.com`.

На CHR токен лежит в переменной окружения `CF_API_TOKEN` контейнера `caddy`
(env-список `caddy`); в Caddyfile он подставляется как `{env.CF_API_TOKEN}`.
Как и `SECRET_KEY`, значение видно в `/container/envs print` и в `/export`.

### Лимиты Let's Encrypt и ZeroSSL

Let's Encrypt выдаёт не больше 5 сертификатов в неделю на один и тот же набор
имён и не больше 50 в неделю на зарегистрированный домен. Каждая нода получает
свой сертификат сама, поэтому шесть нод за неделю с одним `*.example.com`
упрутся в первый лимит.

Запасной центр сертификации — ZeroSSL. Caddy обращается к нему, только если
задан `acme_email`: без адреса при отказе Let's Encrypt нода остаётся без
сертификата и повторяет попытки. С `acme_email` адрес попадает в глобальный
блок Caddyfile и в блок `tls` сайта (для сайта с DNS-01 запасной список
центров строится по адресу из `tls`).

### Перенос сертификата с другой ноды

Каталог `/data` контейнера смонтирован из `caddy_data` на CHR, поэтому
сертификат переживает пересоздание контейнера. Чтобы не запрашивать
сертификат заново на каждой новой ноде, его можно взять с уже работающей:

1. На рабочей ноде в Files скопировать каталог
   `caddy_data/caddy/certificates/<центр>/<имя>/` — например
   `acme-v02.api.letsencrypt.org-directory/wildcard_.example.com/` или
   `acme.zerossl.com-v2-dv90/wildcard_.example.com/`; в нём файлы `.crt`,
   `.key` и `.json`.
2. На новой ноде до первого запуска контейнера `caddy` положить его по тому же
   пути в `caddy_data` (Winbox → Files или SFTP с адреса из `WhiteList`).
3. Запустить контейнер: Caddy возьмёт сертификат из хранилища и будет продлевать
   его сам за треть срока до окончания.

Продлевает сертификат каждая нода отдельно, так что перенос снимает нагрузку
на лимиты при раскатке, но не при продлении.

## Обработка ошибок

До ответа REST API любая ошибка останавливает выполнение. После — каждый этап
находится в `block`/`rescue`: ошибка записывается в `deploy_failures`, в лог
выводится `SKIPPED STAGE '<этап>' at task '<задача>': <ошибка>`, выполнение
продолжается со следующего этапа. Задача `Report the CHR deployment result`
выводит список пропущенных этапов и завершает запуск со статусом failed, если
не задан `fail_on_skipped_stages=false`.

Плейбук выполняется один раз на VPS с Ubuntu или Debian. Повторный запуск на
уже установленном CHR не поддерживается: REST-запросы создают объекты и
завершаются ошибкой на существующих.

## Версия RouterOS

`chr_version` принимает три вида значений:

- `latest` (по умолчанию) — версия релиза с пометкой Latest в
  `chr_image_repo`, определяется по перенаправлению
  `https://github.com/<chr_image_repo>/releases/latest`;
- `long-term` — версия из `https://upgrade.mikrotik.com/routeros/NEWESTa7.long-term`;
- конкретная версия, например `7.24.5`.

Используется релиз `chr-<версия>-container-rose-advanced`. Ассет зависит от
`chr_boot_mode`: `chr-<версия>-container-rose.img` для BIOS,
`chr-<версия>-container-rose-uefi.img` для UEFI (раздел 1 в FAT16, GPT с
гибридным MBR). В режиме `auto` выбор определяется наличием
`/sys/firmware/efi` в Linux на VPS. Релизы, собранные до появления
UEFI-образов, содержат только BIOS-образ. SHA-256 образа берётся из файла
`<ассет>.sha256` того же релиза; если задан `chr_asset_sha256`, образ
сверяется с ним. GitHub API не используется.
Если github.com не отвечает с VPS, ссылка на последний релиз, файл
`.sha256` и сам образ запрашиваются через `github_proxy`
(по умолчанию `https://gh-proxy.com/`). Образ по-прежнему сверяется с
SHA-256; чтобы не доверять сумме, полученной через прокси, задайте
`chr_asset_sha256`.
При отсутствии релиза или несовпадении SHA-256 выполнение останавливается до
записи на диск. Определённая версия выводится в лог задачей
`Show the RouterOS version being installed` вместе с режимом загрузки и
именем ассета.

## Лицензия

[GNU AGPL-3.0](LICENSE).

RouterOS — продукт MikroTik, Remnawave — отдельный проект; репозиторий с ними
не связан.

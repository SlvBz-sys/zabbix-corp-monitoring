# Runbook

Короткие рецепты: как добавить узел, что делать с типовыми алертами,
как живёт бэкап.

## Добавить Linux-сервер

1. Установить агент:

   ```bash
   sudo apt install zabbix-agent
   sudo systemctl enable --now zabbix-agent
   ```

2. В `/etc/zabbix/zabbix_agentd.conf` указать адрес сервера:

   ```ini
   Server=<ZABBIX_SERVER_IP>
   ServerActive=<ZABBIX_SERVER_IP>
   Hostname=srv-new-01
   ```

3. В Zabbix: **Сбор данных → Узлы сети → Создать узел**.
   - Имя — как `Hostname` в конфиге агента.
   - Группа — `Linux servers`.
   - Интерфейс — агент, IP, порт 10050.
   - Шаблон — `Linux by Zabbix agent`.
   - Теги — `class:os`, `target:linux`.

4. Проверить: через минуту `ZBX` зелёный, в «Последних данных» появились
   метрики.

## Добавить Windows-сервер

1. Пакет агента установить централизованно через KSC (пакетная задача),
   в параметрах указать сервер и `Hostname`.
2. В Zabbix создать узел с шаблоном `Windows by Zabbix agent`,
   тегами `class:os`, `target:windows`.
3. Разрешить входящий TCP/10050 с сервера Zabbix (правило в брандмауэре
   Windows создаётся установщиком, но проверить стоит).
4. Проверить службу `Zabbix Agent` и доступность порта.

## Добавить SNMP-устройство

1. На устройстве включить SNMP v2c, задать community, разрешить чтение
   с адреса Zabbix-сервера.
2. На всех межсетевых экранах по пути — разрешить UDP/161 от сервера
   к устройству и ответный трафик.
3. Проверить с сервера до добавления в Zabbix:

   ```bash
   snmpwalk -v2c -c <community> <ip> 1.3.6.1.2.1.1
   ```

   Пусто или таймаут — сначала сеть и МЭ, потом Zabbix.

4. В Zabbix: узел, интерфейс SNMP, шаблон под модель, теги
   `class:network`, `target:mikrotik`.

## Типовые алерты

| Триггер | Что проверить | Действие |
| --- | --- | --- |
| `Zabbix agent is not available` | служба агента, сеть, 10050 | перезапустить агент, проверить МЭ |
| `FS […]: Space is low/critical` | `df -h`, крупные каталоги | чистка, расширение тома |
| `High CPU utilization` | `top`, процессы | найти источник, проверить шаблонные проверки |
| `Service … is not running` | `services.msc`, автозапуск | запустить, проверить зависимости |
| `Ethernet has changed to lower speed` | кабель, порт коммутатора | заменить патч-корд, проверить порт |
| `High swap space usage` | `free -m`, память | увеличить RAM, найти утечку |

## Бэкап базы Zabbix

База — PostgreSQL, дамп снимается `pg_dump` по cron.

```bash
#!/usr/bin/env bash
# /etc/zabbix/backup-db.sh
set -euo pipefail

BACKUP_DIR=/backup/zabbix
RETENTION_DAYS=<RETENTION_DAYS>
mkdir -p "$BACKUP_DIR"
STAMP=$(date +%F)

pg_dump -U zabbix -h 127.0.0.1 zabbix \
  | gzip -9 > "$BACKUP_DIR/zabbix-$STAMP.sql.gz"

# ротация по согласованному сроку хранения
find "$BACKUP_DIR" -name 'zabbix-*.sql.gz' -mtime +"$RETENTION_DAYS" -delete
```

Пароль не хранится в скрипте — используется `~/.pgpass` с правами `600`
у пользователя, от которого работает cron.

Расписание:

```cron
@daily /etc/zabbix/backup-db.sh >> /var/log/zabbix-backup.log 2>&1
```

Восстановление (на тестовой ВМ, не на рабочей):

```bash
gunzip -c /backup/zabbix/zabbix-<DATE>.sql.gz | psql -U zabbix -d zabbix
```

Проверка: раз в квартал поднять копию на тестовой ВМ и убедиться, что
интерфейс открывается и данные на месте. Бэкап не считается рабочим,
пока не проверено восстановление.

## Обновление Zabbix

1. Снять бэкап БД и конфигов.
2. Прочитать release notes целевой версии (обновление в пределах LTS-ветки).
3. Остановить сервер и веб-интерфейс.
4. Обновить пакеты, при необходимости — фронтенд.
5. Запустить, проверить: узлы зелёные, данные идут, проблемы отображаются.

## Плановые работы

Перед ремонтом электрики или обновлением — maintenance-окно на затронутые
узлы, иначе восстановление питания даст шторм ложных срабатываний.

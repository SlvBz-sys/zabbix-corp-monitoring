#!/usr/bin/env python3
"""Сбор сводной статистики Zabbix через API. Только чтение.

Пример:
    ZBX_URL=http://<zabbix-host>:8081 ZBX_USER=Admin ZBX_PASS=... python3 scripts/collect-stats.py
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request


class Api:
    def __init__(self, url, user, password):
        self.url = url.rstrip("/") + "/api_jsonrpc.php"
        self.user = user
        self.password = password
        self.token = None
        self._id = 0

    def call(self, method, params=None):
        self._id += 1
        payload = {"jsonrpc": "2.0", "method": method, "params": params or {}, "id": self._id}
        if self.token and method != "apiinfo.version":
            payload["auth"] = self.token
        request = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json-rpc"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.load(response)
        except urllib.error.URLError as exc:
            raise SystemExit(f"API недоступен: {exc}") from exc
        if "error" in body:
            raise SystemExit(f"{method}: {body['error']}")
        return body["result"]

    def login(self):
        try:
            self.token = self.call("user.login", {"username": self.user, "password": self.password})
        except SystemExit:
            self.token = self.call("user.login", {"user": self.user, "password": self.password})

    def logout(self):
        if self.token:
            try:
                self.call("user.logout")
            except SystemExit:
                pass


def main():
    url = os.environ.get("ZBX_URL")
    user = os.environ.get("ZBX_USER", "Admin")
    password = os.environ.get("ZBX_PASS")
    if not url or not password:
        print("нужны ZBX_URL и ZBX_PASS (ZBX_USER по умолчанию Admin)", file=sys.stderr)
        return 1

    api = Api(url, user, password)
    api.login()
    try:
        hosts = api.call("host.get", {"output": ["hostid", "host", "status"]})
        now = int(time.time())
        events = api.call(
            "event.get",
            {
                "output": ["eventid"],
                "time_from": now - 30 * 86400,
                "value": 1,
                "source": 0,
                "limit": 100000,
            },
        )
        problems = api.call("problem.get", {"output": ["eventid", "severity"]})
        hostids = [host["hostid"] for host in hosts]
        items_total = api.call("item.get", {"countOutput": True, "hostids": hostids})
        triggers_total = api.call("trigger.get", {"countOutput": True, "hostids": hostids})

        print(f"Zabbix {api.call('apiinfo.version')}")
        print(f"узлов: {len(hosts)} (активных {sum(1 for h in hosts if h['status'] == '0')})")
        print(f"элементов: {int(items_total)}")
        print(f"триггеров: {int(triggers_total)}")
        print(f"открытых проблем: {len(problems)}")
        print(f"событий-проблем за 30 дней: {len(events)}")
        print(f"в среднем за сутки: {len(events) / 30:.1f}")
        by_sev = {}
        for problem in problems:
            by_sev[problem["severity"]] = by_sev.get(problem["severity"], 0) + 1
        print("открытые проблемы по важности:", json.dumps(by_sev, sort_keys=True))
    finally:
        api.logout()
    return 0


if __name__ == "__main__":
    sys.exit(main())

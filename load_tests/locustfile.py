"""Клуб қонағының мінез-құлқы: картаны қарау, ойын іздеу, брондау, бас тарту.

Тек жергілікті оқшау серверге қарсы іске қосылады (app.qa.runner ашады).
"""

import os
from datetime import UTC, datetime, timedelta
from itertools import count
from urllib.parse import urlparse

from locust import HttpUser, between, events, task

user_numbers = count()


@events.test_start.add_listener
def only_localhost(environment, **_):
    if urlparse(environment.host).hostname != "127.0.0.1":
        raise SystemExit("Жүктемелік тест тек 127.0.0.1 адресіне рұқсат етілген")


class ClubGuest(HttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self):
        self.number = next(user_numbers)
        self.step = 0
        response = self.client.post(
            "/api/auth/login",
            json={
                "email": f"load{self.number:03}@example.com",
                "password": os.environ["VGH_LOAD_PASSWORD"],
            },
        )
        self.headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
        self.computers = [
            c["id"] for c in self.client.get("/api/computers").json() if c["status"] == "available"
        ]

    @task(5)
    def view_map(self):
        self.client.get("/api/computers")

    @task(3)
    def view_stats(self):
        self.client.get("/api/stats")

    @task(3)
    def search_games(self):
        self.client.get("/api/games?search=шутер", name="/api/games?search")

    @task(2)
    def my_bookings(self):
        self.client.get("/api/bookings", headers=self.headers)

    @task(2)
    def book_and_cancel(self):
        # Әр пайдаланушының өз уақыты бар, сондықтан 409 шықса, бұл нағыз қате.
        self.step += 1
        start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(
            days=2 + self.number // len(self.computers), hours=self.step % 24
        )
        payload = {
            "computer_id": self.computers[self.number % len(self.computers)],
            "start_at": start.isoformat(),
            "hours": 1,
        }
        response = self.client.post("/api/bookings", json=payload, headers=self.headers)
        if response.status_code == 201:
            self.client.delete(
                f"/api/bookings/{response.json()['id']}",
                headers=self.headers,
                name="/api/bookings/{id}",
            )

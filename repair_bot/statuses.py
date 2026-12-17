from enum import Enum


class Status(str, Enum):
    ACCEPTED = "accepted"
    APPROVAL = "approval"
    REPAIR = "repair"
    READY = "ready"
    ISSUED = "issued"


# как статус видит клиент
LABELS = {
    Status.ACCEPTED: "Принято",
    Status.APPROVAL: "Ждём согласования",
    Status.REPAIR: "В ремонте",
    Status.READY: "Готово",
    Status.ISSUED: "Выдано",
}

HINTS = {
    Status.ACCEPTED: "Технику приняли, мастер скоро посмотрит.",
    Status.APPROVAL: "Мастер нашёл причину и ждёт вашего ответа по цене.",
    Status.REPAIR: "Цена согласована, мастер чинит.",
    Status.READY: "Можно забирать.",
    Status.ISSUED: "Техника у вас. Спасибо, что выбрали нас!",
}

ORDER = list(Status)


def label(status: Status | str) -> str:
    return LABELS[Status(status)]


def step(status: Status | str) -> int:
    """Номер шага с единицы, нужен для полоски прогресса"""
    return ORDER.index(Status(status)) + 1

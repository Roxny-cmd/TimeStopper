def calculate_time(arg: str, time: int):
    """
    Утилита для высчитывания указанного времени лимита в разных системах
    """
    default_time = 0
    if time is None or arg is None:
        return default_time
    if time < 0:
        raise ValueError("Время должно быть положительным")

    if arg == "minutes":
        return round(time / 60, 2)
    if arg == "hours":
        return time * 60

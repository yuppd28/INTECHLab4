import random
from dataclasses import dataclass
from typing import List, Dict
import matplotlib.pyplot as plt

@dataclass
class Request:
    req_id: int
    arrival_time: int          # момент надходження заявки
    complexity: str
    priority: int              # 1 - високий, 2 - середній, 3 - низький
    service_time: int          # тривалість обробки
    handled_by: str = "none"
    start_time: int = -1
    end_time: int = -1
    wait_time: int = 0
    resolved: bool = False
    lost: bool = False


def generate_requests(count: int, seed: int = 42) -> List[Request]:
    random.seed(seed)
    requests = []

    for i in range(1, count + 1):
        arrival_time = random.randint(0, 480)  # 8 годин = 480 хв

        comp_roll = random.random()
        if comp_roll < 0.45:
            complexity = "simple"
            service_time = random.randint(3, 6)
        elif comp_roll < 0.80:
            complexity = "medium"
            service_time = random.randint(7, 12)
        else:
            complexity = "hard"
            service_time = random.randint(13, 20)

        pr_roll = random.random()
        if pr_roll < 0.20:
            priority = 1
        elif pr_roll < 0.60:
            priority = 2
        else:
            priority = 3

        requests.append(
            Request(
                req_id=i,
                arrival_time=arrival_time,
                complexity=complexity,
                priority=priority,
                service_time=service_time
            )
        )

    requests.sort(key=lambda r: r.arrival_time)
    return requests

def clone_requests(requests: List[Request]) -> List[Request]:
    copied = []
    for r in requests:
        copied.append(
            Request(
                req_id=r.req_id,
                arrival_time=r.arrival_time,
                complexity=r.complexity,
                priority=r.priority,
                service_time=r.service_time
            )
        )
    return copied


def get_hour_from_minute(minute: int) -> int:
    return minute // 60


def print_separator():
    print("=" * 70)


def simulate_system(
    requests: List[Request],
    scenario_name: str,
    base_operators: int = 3,
    use_chatbot: bool = False,
    chatbot_probability: float = 0.60,
    use_dynamic_staff: bool = False,
    extra_peak_operators: int = 2,
    use_priority_sorting: bool = False,
    max_wait_limit: int = 40
) -> Dict:


    data = clone_requests(requests)

    queue: List[Request] = []
    active_operators = []

    completed: List[Request] = []
    queue_history = []
    handled_per_hour = [0] * 8

    current_request_index = 0
    total_minutes = 480  # 8 годин

    for current_minute in range(total_minutes + 1):
        current_hour = get_hour_from_minute(current_minute)

        while current_request_index < len(data) and data[current_request_index].arrival_time == current_minute:
            req = data[current_request_index]

            # ТЕХНОЛОГІЧНИЙ ПІДХІД: чат-бот обробляє частину простих заявок
            if use_chatbot and req.complexity == "simple":
                if random.random() < chatbot_probability:
                    req.handled_by = "bot"
                    req.start_time = current_minute
                    req.end_time = current_minute
                    req.wait_time = 0
                    req.resolved = True
                    completed.append(req)
                    if current_hour < 8:
                        handled_per_hour[current_hour] += 1
                else:
                    queue.append(req)
            else:
                queue.append(req)

            current_request_index += 1

        still_working = []
        for operator in active_operators:
            if current_minute >= operator["busy_until"]:
                finished_request = operator["request"]
                finished_request.end_time = operator["busy_until"]
                finished_request.resolved = True
                finished_request.handled_by = "operator"
                completed.append(finished_request)

                hour_index = min(get_hour_from_minute(finished_request.end_time), 7)
                handled_per_hour[hour_index] += 1
            else:
                still_working.append(operator)

        active_operators = still_working

        still_waiting = []
        for req in queue:
            waiting_time = current_minute - req.arrival_time
            if waiting_time > max_wait_limit:
                req.lost = True
                req.wait_time = waiting_time
                req.end_time = current_minute
                completed.append(req)
            else:
                still_waiting.append(req)

        queue = still_waiting


        operators_now = base_operators

        if use_dynamic_staff and current_hour in [2, 3, 4]:
            operators_now += extra_peak_operators

        free_operators = operators_now - len(active_operators)


        if use_priority_sorting:
            queue.sort(key=lambda r: (r.priority, r.arrival_time))
        else:
            queue.sort(key=lambda r: r.arrival_time)

        for _ in range(free_operators):
            if not queue:
                break

            req = queue.pop(0)
            req.start_time = current_minute
            req.wait_time = current_minute - req.arrival_time

            active_operators.append({
                "busy_until": current_minute + req.service_time,
                "request": req
            })

        queue_history.append(len(queue))

    for operator in active_operators:
        req = operator["request"]
        req.end_time = operator["busy_until"]
        req.resolved = True
        req.handled_by = "operator"
        completed.append(req)

    for req in queue:
        req.lost = True
        req.wait_time = total_minutes - req.arrival_time
        req.end_time = total_minutes
        completed.append(req)

    total_requests = len(completed)
    resolved_requests = sum(1 for r in completed if r.resolved)
    lost_requests = sum(1 for r in completed if r.lost)
    bot_requests = sum(1 for r in completed if r.handled_by == "bot")
    operator_requests = sum(1 for r in completed if r.handled_by == "operator")

    resolved_waits = [r.wait_time for r in completed if r.resolved]
    avg_wait = sum(resolved_waits) / len(resolved_waits) if resolved_waits else 0

    max_wait = max((r.wait_time for r in completed), default=0)


    sla_good = sum(1 for r in completed if r.resolved and r.wait_time <= 15)
    sla_percent = (sla_good / resolved_requests * 100) if resolved_requests > 0 else 0

    avg_queue = sum(queue_history) / len(queue_history) if queue_history else 0
    max_queue = max(queue_history) if queue_history else 0

    efficiency_score = (
        resolved_requests * 2.0
        + bot_requests * 1.2
        + sla_percent * 1.5
        - lost_requests * 3.0
        - avg_wait * 1.0
        - avg_queue * 0.7
    )

    return {
        "scenario": scenario_name,
        "completed_requests_data": completed,
        "queue_history": queue_history,
        "handled_per_hour": handled_per_hour,
        "total_requests": total_requests,
        "resolved_requests": resolved_requests,
        "lost_requests": lost_requests,
        "bot_requests": bot_requests,
        "operator_requests": operator_requests,
        "avg_wait": round(avg_wait, 2),
        "max_wait": round(max_wait, 2),
        "sla_percent": round(sla_percent, 2),
        "avg_queue": round(avg_queue, 2),
        "max_queue": max_queue,
        "efficiency_score": round(efficiency_score, 2)
    }


def print_results(results: List[Dict]):
    print_separator()
    print("ПОРІВНЯННЯ СЦЕНАРІЇВ")
    print_separator()

    header = (
        f"{'Сценарій':<28}"
        f"{'Оброблено':<12}"
        f"{'Втрачено':<12}"
        f"{'Бот':<8}"
        f"{'Опер.':<8}"
        f"{'Сер.очік.':<12}"
        f"{'SLA %':<10}"
        f"{'Ефект.':<10}"
    )
    print(header)
    print("-" * len(header))

    for r in results:
        line = (
            f"{r['scenario']:<28}"
            f"{r['resolved_requests']:<12}"
            f"{r['lost_requests']:<12}"
            f"{r['bot_requests']:<8}"
            f"{r['operator_requests']:<8}"
            f"{r['avg_wait']:<12}"
            f"{r['sla_percent']:<10}"
            f"{r['efficiency_score']:<10}"
        )
        print(line)

    print_separator()


def print_best_scenario(results: List[Dict]):
    best = max(results, key=lambda x: x["efficiency_score"])
    print("НАЙКРАЩИЙ СЦЕНАРІЙ:")
    print(f"Назва: {best['scenario']}")
    print(f"Інтегральний показник ефективності: {best['efficiency_score']}")
    print_separator()

def plot_comparison(results: List[Dict]):
    scenario_names = [r["scenario"] for r in results]
    avg_waits = [r["avg_wait"] for r in results]
    sla_values = [r["sla_percent"] for r in results]
    lost_values = [r["lost_requests"] for r in results]
    efficiency_values = [r["efficiency_score"] for r in results]

    plt.figure(figsize=(12, 6))
    plt.bar(scenario_names, avg_waits)
    plt.title("Середній час очікування за сценаріями")
    plt.ylabel("Хвилини")
    plt.xticks(rotation=15)
    plt.tight_layout()
    plt.show()

    plt.figure(figsize=(12, 6))
    plt.bar(scenario_names, sla_values)
    plt.title("Рівень SLA за сценаріями")
    plt.ylabel("Відсоток")
    plt.xticks(rotation=15)
    plt.tight_layout()
    plt.show()

    plt.figure(figsize=(12, 6))
    plt.bar(scenario_names, lost_values)
    plt.title("Кількість втрачених заявок")
    plt.ylabel("Кількість")
    plt.xticks(rotation=15)
    plt.tight_layout()
    plt.show()

    plt.figure(figsize=(12, 6))
    plt.bar(scenario_names, efficiency_values)
    plt.title("Інтегральний показник ефективності")
    plt.ylabel("Бали")
    plt.xticks(rotation=15)
    plt.tight_layout()
    plt.show()


def plot_queue_dynamics(result: Dict):
    plt.figure(figsize=(12, 5))
    plt.plot(result["queue_history"])
    plt.title(f"Динаміка довжини черги: {result['scenario']}")
    plt.xlabel("Хвилина")
    plt.ylabel("Кількість заявок у черзі")
    plt.tight_layout()
    plt.show()


def plot_hourly_load(result: Dict):
    hours = list(range(1, 9))
    handled = result["handled_per_hour"]

    plt.figure(figsize=(10, 5))
    plt.plot(hours, handled, marker='o')
    plt.title(f"Кількість оброблених заявок по годинах: {result['scenario']}")
    plt.xlabel("Година роботи")
    plt.ylabel("Кількість заявок")
    plt.xticks(hours)
    plt.tight_layout()
    plt.show()


def main():
    print_separator()
    print("ЛАБОРАТОРНА РОБОТА")
    print("Принцип різнотипності у вирішенні прикладної задачі")
    print("Задача: оптимізація обробки заявок у сервісному центрі")
    print_separator()

    request_count = 180
    base_operators = 3
    seed = 42

    requests = generate_requests(request_count, seed)

    base_result = simulate_system(
        requests=requests,
        scenario_name="Базовий підхід",
        base_operators=base_operators,
        use_chatbot=False,
        use_dynamic_staff=False,
        use_priority_sorting=False
    )

    # 2. Технологічний підхід
    tech_result = simulate_system(
        requests=requests,
        scenario_name="Технологічний підхід",
        base_operators=base_operators,
        use_chatbot=True,
        chatbot_probability=0.65,
        use_dynamic_staff=False,
        use_priority_sorting=False
    )

    # 3. Організаційний підхід
    org_result = simulate_system(
        requests=requests,
        scenario_name="Організаційний підхід",
        base_operators=base_operators,
        use_chatbot=False,
        use_dynamic_staff=True,
        extra_peak_operators=2,
        use_priority_sorting=False
    )

    # 4. Алгоритмічний підхід
    alg_result = simulate_system(
        requests=requests,
        scenario_name="Алгоритмічний підхід",
        base_operators=base_operators,
        use_chatbot=False,
        use_dynamic_staff=False,
        use_priority_sorting=True
    )

    # 5. Комбіноване рішення
    combo_result = simulate_system(
        requests=requests,
        scenario_name="Комбіноване рішення",
        base_operators=base_operators,
        use_chatbot=True,
        chatbot_probability=0.65,
        use_dynamic_staff=True,
        extra_peak_operators=2,
        use_priority_sorting=True
    )

    results = [
        base_result,
        tech_result,
        org_result,
        alg_result,
        combo_result
    ]

    print_results(results)
    print_best_scenario(results)

    print("АНАЛІЗ СИНЕРГЕТИЧНОГО ЕФЕКТУ")
    base_eff = base_result["efficiency_score"]
    combo_eff = combo_result["efficiency_score"]

    print(f"Ефективність базового підходу: {base_eff}")
    print(f"Ефективність комбінованого рішення: {combo_eff}")
    print(f"Приріст ефективності: {round(combo_eff - base_eff, 2)}")

    print(f"Середній час очікування (базовий): {base_result['avg_wait']}")
    print(f"Середній час очікування (комбінований): {combo_result['avg_wait']}")

    print(f"Втрачено заявок (базовий): {base_result['lost_requests']}")
    print(f"Втрачено заявок (комбінований): {combo_result['lost_requests']}")
    print_separator()

    plot_comparison(results)
    plot_queue_dynamics(combo_result)
    plot_hourly_load(combo_result)


if __name__ == "__main__":
    main()
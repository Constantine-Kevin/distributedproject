from Include import *
from Simulator import *
from TraceGen import *
from multiprocessing import Pool
from dataclasses import dataclass
import os
import config


def runSimulation(
    memorySize,
    functionMap,
    invocationMap,
    policy,
    timeLimit,
    functionLimit,
    logInterval,
):
    if policy == "Baseline":
        memorySize = 1e7
    simulator = Simulator(
        memorySize,
        functionMap,
        invocationMap,
        policy,
        timeLimit,
        functionLimit,
        logInterval,
        True,
    )
    simulator.run()
    simulator.dumpStats(f"./log")


@dataclass
class Settings:
    memoryBudget: float
    timeLimit: int
    functionLimit: int


if __name__ == "__main__":
    day = 1
    policies = [
        "TTL",
        "LRU",
        "LFU",
        "GD",
        "LGD",
        "SIZE",
        "COST",
        "FREQ",
        "RAND",
        "Baseline",
    ]

    # in min
    timeLimit = 100
    # in ms
    logInterval = 1e3
    # modify memory budget based on the actual dataset generated
    settings = {
        "Representative": Settings(
            timeLimit=timeLimit,
            functionLimit=400,
            memoryBudget=17e3,
        ),
        "Rare": Settings(
            timeLimit=timeLimit,
            functionLimit=1.5e4,
            memoryBudget=6e4,
        ),
        "Random": Settings(
            timeLimit=timeLimit,
            functionLimit=400,
            memoryBudget=4.5e4,
        ),
    }

    # ensure log folder exists
    os.makedirs("log", exist_ok=True)

    for dataset, setting in settings.items():
        functionMap, invocationMap = load_data(
            config.datasetLocation, 1, dataset
        )
        print(f"Memory budget: {setting.memoryBudget}")
        p = Pool(len(policies))

        for policy in policies:
            p.apply_async(
                runSimulation,
                args=(
                    setting.memoryBudget,
                    functionMap,
                    invocationMap,
                    policy,
                    setting.timeLimit,
                    setting.functionLimit,
                    logInterval,
                ),
            )
        p.close()
        p.join()

        l = []
        for policy in policies:
            log_path = f"log/{policy}.csv"
            if not os.path.exists(log_path):
                print(f"[WARN] Missing log file for {policy}")
                continue

            with open(log_path, "r+", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip()]
                if not lines:
                    print(f"[WARN] Empty log file for {policy}")
                    continue

                try:
                    minMemoryReq = float(lines[0].split(",")[1])
                    parts = lines[-1].split(",")
                    if len(parts) < 6:
                        print(f"[WARN] Invalid line format in {policy}.csv")
                        continue
                    time, coldStartTime, memorySize, excutingTime, nColdStart, nExcution = parts
                    l.append(
                        [
                            policy,
                            int(float(coldStartTime)),
                            memorySize,
                            excutingTime,
                            nColdStart,
                            nExcution,
                            minMemoryReq,
                        ]
                    )
                except Exception as e:
                    print(f"[WARN] Could not parse {policy}.csv: {e}")
                    continue

        if not l:
            print(f"[ERROR] No valid logs found for dataset '{dataset}' — skipping.\n")
            continue

        baseline = l[-1]
        baselineExcutionTime = float(baseline[3])
        l.sort(key=lambda x: x[1])
        print(f"Dataset: {dataset}")
        print("Policy, coldStartTime, %TimeIncrease, %ColdStart, PeakMemory")
        for _ in l:
            (
                policy,
                coldStartTime,
                memorySize,
                excutingTime,
                nColdStart,
                nExcution,
                minMemoryReq,
            ) = _
            try:
                print(
                    f"{policy:8}, {coldStartTime}, "
                    f"{100*(float(excutingTime) - baselineExcutionTime)/baselineExcutionTime:.2f}, "
                    f"{100*float(nColdStart)/float(nExcution):.2f}, {minMemoryReq:.2f}"
                )
            except Exception as e:
                print(f"[WARN] Failed to print summary for {policy}: {e}")
        print("")

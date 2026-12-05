import math
import statistics
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from model import BASE_LINE_TIME, LABELS, Params, SwitchingNode, fmt

EPS = 0.02
BETA = 0.95
TRIALS = 5
TRIAL_TIME = 5000
TRIAL_STEP = 100
OBSERVATION = 10000
PILOT = 20
BOUNDS = ((1.0, 7.0), (1.0, 8.0))
STEPS = (1.0, 0.25)
CHECK_RUNS = 200
CHECK_SEED = 10000
CHECK_TRANSIENTS = (0, 100, 500)
QUANTILE = statistics.NormalDist().inv_cdf((1 + BETA) / 2)


def dynamics(seed):
    model = SwitchingNode(Params(), seed)
    values = []
    for k in range(1, TRIAL_TIME // TRIAL_STEP + 1):
        model.go(k * TRIAL_STEP)
        values.append(model.total_profit() / model.time)
    return values


def transient_period(pool):
    print('t, мкс', *(f'y{i + 1}' for i in range(TRIALS)), sep='\t')
    period = TRIAL_STEP
    for k, values in enumerate(zip(*pool.map(dynamics, range(TRIALS))), 1):
        print(k * TRIAL_STEP, *(f'{value:.4f}' for value in values), sep='\t')
        if max(values) - min(values) >= EPS:
            period = (k + 1) * TRIAL_STEP
    if period > TRIAL_TIME:
        raise RuntimeError('перехідний період перевищує тривалість пробних прогонів')
    return period


def replication(args):
    line_time, seed, transient = args
    model = SwitchingNode(Params(line_time=line_time), seed)
    model.go(transient)
    model.reset_statistics()
    model.go(transient + OBSERVATION)
    return model.results()


def experiment(pool, line_time, transient):
    values, runs = [], PILOT
    while len(values) < runs:
        tasks = [(line_time, seed, transient) for seed in range(len(values), runs)]
        values += [result['efficiency'] for result in pool.map(replication, tasks)]
        runs = math.ceil(statistics.variance(values) / (EPS ** 2 * (1 - BETA)))
    return statistics.fmean(values), len(values)


def levels(low, high, step):
    count = round((high - low) / step) + 1
    center, half = (high + low) / 2, (high - low) / 2
    return [round(center + half * (-1 + 2 * i / (count - 1)), 6) for i in range(count)]


def search(pool, ranges, step, transient):
    grid = [levels(low, high, step) for low, high in ranges]
    table = {point: experiment(pool, point, transient) for point in product(*grid)}
    print(f'Ефективність, г.о./мкс / кількість прогонів (крок {step} мкс)')
    print('t1\\t2', *(f'{t2:.2f}' for t2 in grid[1]), sep='\t')
    for t1 in grid[0]:
        print(f'{t1:.2f}', *('{:.4f}/{}'.format(*table[t1, t2]) for t2 in grid[1]), sep='\t')
    return max(table, key=table.get)


def sample(pool, line_time, transient):
    seeds = range(CHECK_SEED, CHECK_SEED + CHECK_RUNS)
    return list(pool.map(replication, [(line_time, seed, transient) for seed in seeds]))


def efficiency(results):
    return [result['efficiency'] for result in results]


def interval(values):
    return QUANTILE * statistics.stdev(values) / math.sqrt(len(values))


def compare(results, reference):
    differences = [a - b for a, b in zip(efficiency(results), efficiency(reference))]
    return [fmt(statistics.fmean(efficiency(results))), fmt(statistics.fmean(differences)),
            fmt(interval(differences))]


def average(results):
    mean = {}
    for key, value in results[0].items():
        if isinstance(value, list):
            mean[key] = [statistics.fmean(result[key][i] for result in results) for i in range(len(value))]
        else:
            mean[key] = statistics.fmean(result[key] for result in results)
    return mean


if __name__ == '__main__':
    with ProcessPoolExecutor() as pool:
        transient = transient_period(pool)
        print(f'Перехідний період, мкс: {transient}')

        ranges = BOUNDS
        for step in STEPS:
            best = search(pool, ranges, step, transient)
            print(f'Найкраща точка: t1 = {best[0]:.2f}, t2 = {best[1]:.2f}')
            ranges = [(max(low, value - step), min(high, value + step))
                      for value, (low, high) in zip(best, BOUNDS)]

        neighbours = product(*(levels(low, high, step) for low, high in ranges))
        samples = {point: sample(pool, point, transient)
                   for point in dict.fromkeys([BASE_LINE_TIME, best, *neighbours])}
        print(f'Перевірка найкращої точки: {CHECK_RUNS} прогонів, зерна від {CHECK_SEED}, '
              f'довірча ймовірність {BETA}')
        print('t1', 't2', 'Ефективність', 'Різниця з найкращою точкою', 'Довірчий інтервал, +/-', sep='\t')
        for point, results in samples.items():
            print(f'{point[0]:.2f}', f'{point[1]:.2f}', *compare(results, samples[best]), sep='\t')

        print(f'Вплив перехідного періоду в точці t1 = {best[0]:.2f}, t2 = {best[1]:.2f}')
        print('Перехідний період, мкс', 'Ефективність', f'Різниця з періодом {transient} мкс',
              'Довірчий інтервал, +/-', sep='\t')
        for period in CHECK_TRANSIENTS:
            print(period, *compare(sample(pool, best, period), samples[best]), sep='\t')
        print(transient, *compare(samples[best], samples[best]), sep='\t')

        estimates = [samples[BASE_LINE_TIME], samples[best]]
        means = [average(results) for results in estimates]
        print('Характеристика', 'Початкові значення', 'Оптимальні значення', sep='\t')
        print('Час передачі, мкс', fmt(list(BASE_LINE_TIME)), fmt(list(best)), sep='\t')
        for key, label in LABELS.items():
            print(label, *(fmt(mean[key]) for mean in means), sep='\t')
        print('Середнє квадратичне відхилення ефективності',
              *(fmt(statistics.stdev(efficiency(results))) for results in estimates), sep='\t')
        print('Довірчий інтервал ефективності, +/-',
              *(fmt(interval(efficiency(results))) for results in estimates), sep='\t')

from dataclasses import replace

from model import Params, SwitchingNode

PROTOCOL_TIME = 30
TIME_MOD = 10000
SEED = 1

HEADER = ['надх1', 'надх2', 'обробка', 'лінія1', 'лінія2', 'ліміт',
          'надійшло1', 'надійшло2', 'відмов1', 'відмов2', 'передано1', 'передано2',
          'Pвідм1', 'Pвідм2', 'зав.проц', 'зав.лін1', 'зав.лін2', 'всист1', 'всист2', 'ефект']

BASE = Params()
VARIANTS = [
    BASE,
    replace(BASE, arrival_mean=(12.0, 5.0)),
    replace(BASE, arrival_mean=(6.0, 2.5)),
    replace(BASE, line_time=(3.5, 8.0)),
    replace(BASE, line_time=(7.0, 16.0)),
    replace(BASE, process_mean=6.0),
    replace(BASE, limit=1),
    replace(BASE, limit=10),
]


def row(params):
    model = SwitchingNode(params, SEED)
    model.go(TIME_MOD)
    results = model.results()
    return [*params.arrival_mean, params.process_mean, *params.line_time, params.limit,
            *results['arrived'], *results['refused'], *results['transmitted'],
            *results['refusal_probability'], results['processor_load'], *results['line_load'],
            *results['in_system'], results['efficiency']]


SwitchingNode(BASE, SEED, protocol=True).go(PROTOCOL_TIME)

print(*(f'{name:>9}' for name in HEADER))
for params in VARIANTS:
    print(*(f'{value:>9}' if isinstance(value, int) else f'{value:>9.4g}' for value in row(params)))

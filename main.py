from model import LABELS, Params, SwitchingNode, fmt

TIME_MOD = 10000
SEED = 1

model = SwitchingNode(Params(), SEED)
model.go(TIME_MOD)
print(f'Час моделювання, мкс: {TIME_MOD}')
for key, value in model.results().items():
    print(f'{LABELS[key]}: {fmt(value)}')

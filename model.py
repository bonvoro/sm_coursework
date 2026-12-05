from dataclasses import dataclass

from petri import ArcIn, ArcOut, PetriNet, PetriObjModel, PetriP, PetriSim, PetriT

BASE_LINE_TIME = (7.0, 8.0)

LABELS = {
    'arrived': 'Надійшло повідомлень',
    'refused': 'Отримали відмову',
    'transmitted': 'Передано повідомлень',
    'refusal_probability': 'Ймовірність відмови',
    'processor_load': 'Завантаження процесора',
    'line_load': 'Завантаження вихідної лінії',
    'input_buffer': 'Середня кількість у вхідному буфері',
    'output_buffer': 'Середня кількість у вихідному буфері',
    'in_system': 'Середня кількість у системі',
    'efficiency': 'Економічна ефективність, г.о./мкс',
}


@dataclass(frozen=True)
class Params:
    arrival_mean: tuple = (6.0, 5.0)
    arrival_dev: tuple = (1.0, 1.0)
    process_mean: float = 2.0
    process_dev: float = 1.0
    line_time: tuple = BASE_LINE_TIME
    limit: int = 3
    profit: tuple = (20.0, 40.0)
    speedup_cost: tuple = (2.0, 4.0)


def net_direction(number, mean, deviation, limit):
    generator = PetriP('генератор', 1)
    message = PetriP('надійшло повідомлення')
    free = PetriP('вільні місця', limit)
    buffer = PetriP('вхідний буфер')
    arrivals = PetriP('кількість надходжень')
    refusals = PetriP('кількість відмов')
    arrival = PetriT('надходження', mean, deviation, 'norm')
    accept = PetriT('прийняття', priority=1)
    refuse = PetriT('відмова')
    return PetriNet(
        f'Напрямок{number}',
        [generator, message, free, buffer, arrivals, refusals],
        [arrival, accept, refuse],
        [ArcIn(generator, arrival), ArcIn(message, accept), ArcIn(free, accept), ArcIn(message, refuse)],
        [ArcOut(arrival, generator), ArcOut(arrival, message), ArcOut(arrival, arrivals),
         ArcOut(accept, buffer), ArcOut(refuse, refusals)])


def net_processor(mean, deviation):
    free = PetriP('процесор вільний', 1)
    places, transitions, arcs_in, arcs_out = [free], [], [], []
    for number in (1, 2):
        buffer_in = PetriP(f'вхідний буфер {number}')
        buffer_out = PetriP(f'вихідний буфер {number}')
        processing = PetriT(f'обробка {number}', mean, deviation, 'unif')
        places += [buffer_in, buffer_out]
        transitions.append(processing)
        arcs_in += [ArcIn(buffer_in, processing), ArcIn(free, processing)]
        arcs_out += [ArcOut(processing, free), ArcOut(processing, buffer_out)]
    return PetriNet('Процесор', places, transitions, arcs_in, arcs_out)


def net_line(number, time):
    buffer = PetriP('вихідний буфер')
    free = PetriP('лінія вільна', 1)
    transmitted = PetriP('кількість переданих')
    released = PetriP('вільні місця')
    transmission = PetriT('передача', time)
    return PetriNet(
        f'Лінія{number}',
        [buffer, free, transmitted, released],
        [transmission],
        [ArcIn(buffer, transmission), ArcIn(free, transmission)],
        [ArcOut(transmission, free), ArcOut(transmission, transmitted), ArcOut(transmission, released)])


class SwitchingNode(PetriObjModel):
    def __init__(self, params=Params(), seed=None, protocol=False):
        self.params = params
        self.directions = [
            PetriSim(net_direction(i + 1, params.arrival_mean[i], params.arrival_dev[i], params.limit))
            for i in range(2)]
        self.processor = PetriSim(net_processor(params.process_mean, params.process_dev))
        self.lines = [PetriSim(net_line(i + 1, params.line_time[i])) for i in range(2)]
        for i in range(2):
            self.directions[i].share('вхідний буфер', self.processor, f'вхідний буфер {i + 1}')
            self.lines[i].share('вихідний буфер', self.processor, f'вихідний буфер {i + 1}')
            self.lines[i].share('вільні місця', self.directions[i], 'вільні місця')
        super().__init__(self.directions + [self.processor] + self.lines, seed, protocol)

    def message_profit(self, i):
        params = self.params
        return params.profit[i] - params.speedup_cost[i] * max(0.0, BASE_LINE_TIME[i] - params.line_time[i])

    def total_profit(self):
        return sum(self.message_profit(i) * self.count(self.lines[i].place('кількість переданих'))
                   for i in range(2))

    def results(self):
        arrived = [self.count(direction.place('кількість надходжень')) for direction in self.directions]
        refused = [self.count(direction.place('кількість відмов')) for direction in self.directions]
        return {
            'arrived': arrived,
            'refused': refused,
            'transmitted': [self.count(line.place('кількість переданих')) for line in self.lines],
            'refusal_probability': [refused[i] / arrived[i] if arrived[i] else 0.0 for i in range(2)],
            'processor_load': sum(self.mean(transition) for transition in self.processor.transitions),
            'line_load': [self.mean(line.transition('передача')) for line in self.lines],
            'input_buffer': [self.mean(self.processor.place(f'вхідний буфер {i + 1}')) for i in range(2)],
            'output_buffer': [self.mean(self.processor.place(f'вихідний буфер {i + 1}')) for i in range(2)],
            'in_system': [self.params.limit - self.mean(direction.place('вільні місця'))
                          for direction in self.directions],
            'efficiency': self.total_profit() / (self.time - self.time_start),
        }


def fmt(value):
    items = value if isinstance(value, list) else [value]
    return '  '.join(str(item) if isinstance(item, int) else f'{item:.4f}' for item in items)

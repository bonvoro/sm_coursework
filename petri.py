import math
import random


class PetriP:
    def __init__(self, name, mark=0):
        self.name = name
        self.mark = mark
        self.mark_start = mark
        self.sum = 0.0


class PetriT:
    def __init__(self, name, delay=0.0, deviation=0.0, distribution=None, priority=0):
        self.name = name
        self.delay = delay
        self.deviation = deviation
        self.distribution = distribution
        self.priority = priority
        self.arcs_in = []
        self.arcs_out = []
        self.time_out = []
        self.min_time = math.inf
        self.sum = 0.0

    def generate_delay(self, rng):
        if self.distribution == 'norm':
            delay = rng.gauss(self.delay, self.deviation)
            while delay < 0:
                delay = rng.gauss(self.delay, self.deviation)
            return delay
        if self.distribution == 'unif':
            return rng.uniform(self.delay - self.deviation, self.delay + self.deviation)
        return self.delay

    def condition(self):
        for arc in self.arcs_in:
            if arc.place.mark < arc.k:
                return False
        return True

    def act_in(self, time, rng):
        for arc in self.arcs_in:
            arc.place.mark -= arc.k
        self.time_out.append(time + self.generate_delay(rng))
        self.min_time = min(self.time_out)

    def act_out(self):
        for arc in self.arcs_out:
            arc.place.mark += arc.k
        self.time_out.remove(self.min_time)
        self.min_time = min(self.time_out, default=math.inf)


class ArcIn:
    def __init__(self, place, transition, k=1):
        self.place = place
        self.transition = transition
        self.k = k


class ArcOut:
    def __init__(self, transition, place, k=1):
        self.transition = transition
        self.place = place
        self.k = k


class PetriNet:
    def __init__(self, name, places, transitions, arcs_in, arcs_out):
        self.name = name
        self.places = places
        self.transitions = transitions
        for arc in arcs_in:
            arc.transition.arcs_in.append(arc)
        for arc in arcs_out:
            arc.transition.arcs_out.append(arc)
        for transition in transitions:
            if not transition.arcs_in or not transition.arcs_out:
                raise ValueError(f'{name}: перехід "{transition.name}" не має вхідних або вихідних позицій')


class PetriSim:
    def __init__(self, net):
        self.name = net.name
        self.places = list(net.places)
        self.transitions = net.transitions
        self.time_min = math.inf

    def place(self, name):
        return next(place for place in self.places if place.name == name)

    def transition(self, name):
        return next(transition for transition in self.transitions if transition.name == name)

    def share(self, name, other, other_name):
        own = self.place(name)
        common = other.place(other_name)
        self.places[self.places.index(own)] = common
        for transition in self.transitions:
            for arc in transition.arcs_in + transition.arcs_out:
                if arc.place is own:
                    arc.place = common

    def is_ready(self):
        for transition in self.transitions:
            if transition.condition():
                return True
        return False

    def find_active(self):
        return [transition for transition in self.transitions if transition.condition()]

    def do_conflict(self, active, rng):
        if len(active) == 1:
            return active[0]
        priority = max(transition.priority for transition in active)
        candidates = [transition for transition in active if transition.priority == priority]
        return candidates[0] if len(candidates) == 1 else rng.choice(candidates)

    def event_min(self):
        self.time_min = min(transition.min_time for transition in self.transitions)

    def input(self, time, rng):
        entered = []
        active = self.find_active()
        while active:
            transition = self.do_conflict(active, rng)
            transition.act_in(time, rng)
            entered.append(transition)
            active = self.find_active()
        self.event_min()
        return entered

    def output(self, time):
        exited = []
        for transition in self.transitions:
            while transition.min_time == time:
                transition.act_out()
                exited.append(transition)
        self.event_min()
        return exited


class PetriObjModel:
    def __init__(self, objects, seed=None, protocol=False):
        self.objects = objects
        self.rng = random.Random(seed)
        self.protocol = protocol
        self.places = list({id(place): place for obj in objects for place in obj.places}.values())
        self.transitions = [transition for obj in objects for transition in obj.transitions]
        self.time = 0.0
        self.time_start = 0.0
        if protocol:
            for obj in objects:
                print(f'{obj.name}: {", ".join(place.name for place in obj.places)}')
        entered = self.input()
        if protocol:
            self.print_protocol([], entered)

    def output(self):
        exited = []
        for obj in self.objects:
            if obj.time_min == self.time:
                exited += [(obj, transition) for transition in obj.output(self.time)]
        return exited

    def input(self):
        ready = [obj for obj in self.objects if obj.is_ready()]
        self.rng.shuffle(ready)
        entered = []
        for obj in ready:
            entered += [(obj, transition) for transition in obj.input(self.time, self.rng)]
        return entered

    def go(self, time_mod):
        while True:
            time_next = min(obj.time_min for obj in self.objects)
            if time_next > time_mod:
                self.do_statistics(time_mod - self.time)
                self.time = time_mod
                return
            self.do_statistics(time_next - self.time)
            self.time = time_next
            exited = self.output()
            entered = self.input()
            if self.protocol:
                self.print_protocol(exited, entered)

    def do_statistics(self, delta):
        if delta > 0:
            for place in self.places:
                place.sum += place.mark * delta
            for transition in self.transitions:
                transition.sum += len(transition.time_out) * delta

    def reset_statistics(self):
        self.time_start = self.time
        for place in self.places:
            place.sum = 0.0
            place.mark_start = place.mark
        for transition in self.transitions:
            transition.sum = 0.0

    def mean(self, element):
        return element.sum / (self.time - self.time_start)

    def count(self, place):
        return place.mark - place.mark_start

    def print_protocol(self, exited, entered):
        def names(fired):
            return ', '.join(f'{obj.name}.{transition.name}' for obj, transition in fired) or '-'

        marking = ' '.join(f'{obj.name}{[place.mark for place in obj.places]}' for obj in self.objects)
        print(f't={self.time:.4f} | вихід: {names(exited)} | вхід: {names(entered)} | {marking}')

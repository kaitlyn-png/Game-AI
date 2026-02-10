import copy
import heapq
import metrics
import multiprocessing.pool as mpool
import os
import random
import shutil
import time
import math

width = 200
height = 16

options = [
    "-",  # an empty space
    "X",  # a solid wall
    "?",  # a question mark block with a coin
    "M",  # a question mark block with a mushroom
    "B",  # a breakable block
    "o",  # a coin
    "|",  # a pipe segment
    "T",  # a pipe top
    "E",  # an enemy
    #"f",  # a flag, do not generate
    #"v",  # a flagpole, do not generate
    #"m"  # mario's start position, do not generate
]

# The level as a grid of tiles


class Individual_Grid(object):
    __slots__ = ["genome", "_fitness"]

    def __init__(self, genome):
        self.genome = copy.deepcopy(genome)
        self._fitness = None

    # Update this individual's estimate of its fitness.
    # This can be expensive so we do it once and then cache the result.
    def calculate_fitness(self):
        measurements = metrics.metrics(self.to_level())
        # Print out the possible measurements or look at the implementation of metrics.py for other keys:
        # print(measurements.keys())
        # Default fitness function: Just some arbitrary combination of a few criteria.  Is it good?  Who knows?
        # STUDENT Modify this, and possibly add more metrics.  You can replace this with whatever code you like.
        coefficients = dict(
            meaningfulJumpVariance=0.5,
            negativeSpace=0.6,
            pathPercentage=0.5,
            emptyPercentage=0.6,
            linearity=-0.5,
            solvability=2.0
        )
        self._fitness = sum(map(lambda m: coefficients[m] * measurements[m],
                                coefficients))
        return self

    # Return the cached fitness value or calculate it as needed.
    def fitness(self):
        if self._fitness is None:
            self.calculate_fitness()
        return self._fitness

    # Mutate a genome into a new genome.  Note that this is a _genome_, not an individual!
    def mutate(self, genome):
        # STUDENT implement a mutation operator, also consider not mutating this individual
        # STUDENT also consider weighting the different tile types so it's not uniformly random
        # STUDENT consider putting more constraints on this to prevent pipes in the air, etc
        # Mutation: per-tile edits with constraints for pipes/enemies.
        mutation_rate = 0.05
        left = 1
        right = width - 1
        tile_choices = ["-", "X", "?", "M", "B", "o", "T", "E"]
        tile_weights = [0.45, 0.16, 0.08, 0.05, 0.08, 0.10, 0.03, 0.05]
        solid_tiles = {"X", "B", "?", "M", "T", "|"}
        max_jump = 4  # jumpable platforms
        max_pipe_height = 4  # keep pipes jumpable

        def can_jump_to(x, y):
            for y2 in range(y + 1, height):
                if y2 == height - 1 or genome[y2][x] in solid_tiles:
                    return (y2 - y) <= max_jump
            return False

        # keep at least 3 tiles of vertical spacing between blocks.
        def has_vertical_spacing(x, y, gap=3):
            for dy in range(1, gap):
                if y - dy >= 0 and genome[y - dy][x] in solid_tiles:
                    return False
                if y + dy < height and genome[y + dy][x] in solid_tiles:
                    return False
            return True

        # keep platforms high enough so the player is not blocked by them and can jump
        def above_player_height(x, y):
            if y + 1 < height and genome[y + 1][x] in solid_tiles:
                return y <= height - 5
            if y + 2 < height and genome[y + 2][x] in solid_tiles:
                return y <= height - 5
            return True

        # require clearance under platforms 
        def has_walkthrough_clearance(x, y, clearance=2):
            for dy in range(1, clearance + 1):
                if y + dy >= height or genome[y + dy][x] in solid_tiles:
                    return False
            return True

        # place blocks as platforms instead of single tiles.
        def place_platform(start_x, y, length, base_tile):
            end_x = min(right - 1, start_x + length - 1)
            for px in range(start_x, end_x + 1):
                if not can_jump_to(px, y):
                    continue
                if genome[y][px] != "-":
                    continue
                if not has_vertical_spacing(px, y):
                    continue
                if not above_player_height(px, y):
                    continue
                if not has_walkthrough_clearance(px, y):
                    continue
                # dont place blocks under other blocks that can be broken
                if y - 1 >= 0 and genome[y - 1][px] in {"?", "M"}:
                    continue
                if base_tile in {"?", "M", "B"} and genome[y + 1][px] != "-":
                    genome[y][px] = "X"
                else:
                    genome[y][px] = base_tile
                if genome[y - 1][px] == "-" and random.random() < 0.5:
                    genome[y - 1][px] = "o"

        # pipe spacing (6-10 tiles apart) 
        pipe_columns = {x for y in range(height - 1) for x in range(left, right) if genome[y][x] == "T"}

        def pipe_spacing_ok(x, min_gap=6, max_gap=10):
            if not pipe_columns:
                return True
            nearest = min(abs(x - px) for px in pipe_columns)
            return min_gap <= nearest <= max_gap

        def place_pipe(x, pipe_height):
            top_y = height - 1 - pipe_height
            if not (top_y <= height - 3):
                return False
            if not pipe_spacing_ok(x):
                return False
            if genome[top_y][x] != "-":
                return False
            genome[top_y][x] = "T"
            for y2 in range(top_y + 1, height - 1):
                genome[y2][x] = "|"
            pipe_columns.add(x)
            # JUMPABLE
            platform_y = max(1, min(top_y - 2, height - 3))
            if can_jump_to(x, platform_y):
                place_platform(max(left, x - 4), platform_y, random.randint(3, 5), random.choice(["X", "?", "M", "B"]))
                place_platform(min(right - 1, x + 2), platform_y, random.randint(3, 5), random.choice(["X", "?", "M", "B"]))
            return True

        for y in range(height - 1):
            for x in range(left, right):
                if random.random() < mutation_rate:
                    new_tile = random.choices(tile_choices, weights=tile_weights, k=1)[0]
                    if new_tile == "T":
                        pipe_height = height - 1 - y # SO PIPE ISNT GIGA TALL
                        if y <= height - 3 and pipe_height <= max_pipe_height and pipe_spacing_ok(x):
                            genome[y][x] = "T"
                            for y2 in range(y + 1, height - 1):
                                genome[y2][x] = "|"
                            pipe_columns.add(x)
                            # pipe steps above the player
                            step_tiles = ["X", "?", "M", "B"]
                            for dx, dy in [(-1, 1), (-2, 2)]:
                                step_x = x + dx
                                step_y = y + dy
                                if left <= step_x < right and step_y <= height - 3:
                                    if genome[step_y][step_x] == "-":
                                        step_tile = random.choice(step_tiles)
                                        if (step_tile == "X" or genome[step_y + 1][step_x] == "-") and has_vertical_spacing(step_x, step_y) and has_walkthrough_clearance(step_x, step_y):
                                            genome[step_y][step_x] = step_tile
                            # add a nearby platform so the pipe is jumpable
                            platform_y = max(1, min(y - 2, height - 3))
                            if can_jump_to(x, platform_y):
                                place_platform(max(left, x - 4), platform_y, random.randint(3, 5), random.choice(["X", "?", "M", "B"]))
                                place_platform(min(right - 1, x + 2), platform_y, random.randint(3, 5), random.choice(["X", "?", "M", "B"]))
                        else:
                            genome[y][x] = "-"
                    elif new_tile == "E":
                        if y == height - 2 and genome[height - 1][x] == "X":
                            genome[y][x] = "E"
                        else:
                            genome[y][x] = "-"
                    elif new_tile in {"X", "?", "M", "B"}:
                        # keep block platforms above the player and jumpable
                        if y <= height - 3:
                            place_platform(x, y, random.randint(3, 5), new_tile)
                        else:
                            genome[y][x] = "-"
                    else:
                        genome[y][x] = new_tile

        for x in range(left, right):
            top_y = None
            for y in range(height - 1):
                if genome[y][x] == "T":
                    top_y = y
                    break
            if top_y is None:
                for y in range(height - 1):
                    if genome[y][x] == "|":
                        genome[y][x] = "-"
            else:
                for y in range(0, top_y):
                    if genome[y][x] == "|":
                        genome[y][x] = "-"
                for y in range(top_y + 1, height - 1):
                    genome[y][x] = "|"

        # spawn short platforms from any block type --> 3-5 blocks in length 
        platform_rate = 0.03
        coin_rate = 0.05
        enemy_rate = 0.02
        for x in range(left, right):
            if random.random() < platform_rate:
                y = random.randint(height - 5, height - 3)
                place_platform(x, y, random.randint(3, 5), random.choice(["X", "?", "M", "B"]))
            if random.random() < coin_rate:
                y = random.randint(height - 8, height - 3)
                # coins are in range to be collected 
                if genome[y][x] == "-" and can_jump_to(x, y):
                    for dy in range(1, 4):
                        if y + dy < height and genome[y + dy][x] in solid_tiles:
                            genome[y][x] = "o"
                            break
            if random.random() < enemy_rate:
                if random.random() < 0.6:
                    if genome[height - 2][x] == "-" and genome[height - 1][x] == "X":
                        genome[height - 2][x] = "E"
                else:
                    py = random.randint(height - 8, height - 3)
                    if genome[py][x] == "-" and genome[py + 1][x] in solid_tiles:
                        genome[py][x] = "E"

        # enforce minimum enemies and pipes per level.
        enemy_positions = [(y, x) for y in range(height - 1) for x in range(left, right) if genome[y][x] == "E"]
        missing_enemies = max(0, 4 - len(enemy_positions))
        for _ in range(missing_enemies * 3):
            if missing_enemies <= 0:
                break
            x = random.randint(left, right - 1)
            if genome[height - 2][x] == "-" and genome[height - 1][x] == "X":
                genome[height - 2][x] = "E"
                missing_enemies -= 1
            else:
                py = random.randint(height - 8, height - 3)
                if genome[py][x] == "-" and genome[py + 1][x] in solid_tiles:
                    genome[py][x] = "E"
                    missing_enemies -= 1

        target_pipes = random.choice([2, 4])
        pipe_count = sum(1 for y in range(height - 1) for x in range(left, right) if genome[y][x] == "T")
        missing_pipes = max(0, target_pipes - pipe_count)
        for _ in range(missing_pipes * 5):
            if missing_pipes <= 0:
                break
            x = random.randint(left, right - 1)
            pipe_height = random.randint(2, max_pipe_height)
            if place_pipe(x, pipe_height):
                missing_pipes -= 1

        genome[height - 1][:] = ["X"] * width
        genome[height - 2][0] = "m"
        genome[7][-1] = "v"
        for row in range(8, 14):
            genome[row][-1] = "f"
        for row in range(14, 16):
            genome[row][-1] = "X"
        return genome

    # Create zero or more children from self and other
    def generate_children(self, other):
        new_genome = copy.deepcopy(self.genome)
        # Leaving first and last columns alone...
        # do crossover with other
        left = 1
        right = width - 1
        # Uniform crossover on interior tiles; fixed tiles restored after.
        for y in range(height):
            for x in range(left, right):
                # STUDENT Which one should you take?  Self, or other?  Why?
                # STUDENT consider putting more constraints on this to prevent pipes in the air, etc
                if random.random() < 0.5:
                    new_genome[y][x] = other.genome[y][x]
        # do mutation; note we're returning a one-element tuple here
        mutated_genome = self.mutate(new_genome)
        return (Individual_Grid(mutated_genome),)

    # Turn the genome into a level string (easy for this genome)
    def to_level(self):
        return self.genome

    # These both start with every floor tile filled with Xs
    # STUDENT Feel free to change these
    @classmethod
    def empty_individual(cls):
        g = [["-" for col in range(width)] for row in range(height)]
        g[15][:] = ["X"] * width
        g[14][0] = "m"
        g[7][-1] = "v"
        for col in range(8, 14):
            g[col][-1] = "f"
        for col in range(14, 16):
            g[col][-1] = "X"
        return cls(g)

    @classmethod
    def random_individual(cls):
        # STUDENT consider putting more constraints on this to prevent pipes in the air, etc
        # STUDENT also consider weighting the different tile types so it's not uniformly random
        g = [random.choices(options, k=width) for row in range(height)]
        g[15][:] = ["X"] * width
        g[14][0] = "m"
        g[7][-1] = "v"
        # Ensure the end flag column is always valid.
        for row in range(8, 14):
            g[row][-1] = "f"
        for row in range(14, 16):
            g[row][-1] = "X"
        return cls(g)


def offset_by_upto(val, variance, min=None, max=None):
    val += random.normalvariate(0, variance**0.5)
    if min is not None and val < min:
        val = min
    if max is not None and val > max:
        val = max
    return int(val)


def clip(lo, val, hi):
    if val < lo:
        return lo
    if val > hi:
        return hi
    return val

# Inspired by https://www.researchgate.net/profile/Philippe_Pasquier/publication/220867545_Towards_a_Generic_Framework_for_Automated_Video_Game_Level_Creation/links/0912f510ac2bed57d1000000.pdf


class Individual_DE(object):
    # Calculating the level isn't cheap either so we cache it too.
    __slots__ = ["genome", "_fitness", "_level"]

    # Genome is a heapq of design elements sorted by X, then type, then other parameters
    def __init__(self, genome):
        self.genome = list(genome)
        heapq.heapify(self.genome)
        self._fitness = None
        self._level = None

    # Calculate and cache fitness
    def calculate_fitness(self):
        measurements = metrics.metrics(self.to_level())
        # Fitness: metrics plus DE composition targets.
        coefficients = dict(
            meaningfulJumpVariance=0.5,
            negativeSpace=0.55,
            pathPercentage=0.6,
            emptyPercentage=0.5,
            linearity=-0.4,
            solvability=2.5
        )
        penalties = 0
        counts = {
            "0_hole": 0,
            "1_platform": 0,
            "2_enemy": 0,
            "3_coin": 0,
            "4_block": 0,
            "5_qblock": 0,
            "6_stairs": 0,
            "7_pipe": 0
        }
        for de in self.genome:
            if de[1] in counts:
                counts[de[1]] += 1

        def range_penalty(count, lo, hi, weight):
            if count < lo:
                return -weight * (lo - count)
            if count > hi:
                return -weight * (count - hi)
            return weight * 0.5

        penalties += range_penalty(counts["7_pipe"], 2, 6, 0.6)
        penalties += range_penalty(counts["2_enemy"], 4, 12, 0.5)
        penalties += range_penalty(counts["3_coin"], 6, 24, 0.3)
        penalties += range_penalty(counts["1_platform"], 3, 10, 0.4)
        penalties += range_penalty(counts["4_block"], 6, 20, 0.25)
        penalties += range_penalty(counts["5_qblock"], 4, 14, 0.25)
        penalties += range_penalty(counts["6_stairs"], 1, 6, 0.4)
        penalties += range_penalty(counts["0_hole"], 1, 6, 0.5)

        diversity_bonus = 0.25 * sum(1 for key in counts if counts[key] > 0)
        # less stairs
        if counts["6_stairs"] > 6:
            penalties -= 2
        self._fitness = sum(map(lambda m: coefficients[m] * measurements[m],
                                coefficients)) + penalties + diversity_bonus
        return self

    def fitness(self):
        if self._fitness is None:
            self.calculate_fitness()
        return self._fitness

    def mutate(self, new_genome):
        # STUDENT How does this work? Explain it in your writeup.
        # STUDENT consider putting more constraints on this, to prevent generating weird things

        pipe_xs = [de[0] for de in new_genome if de[1] == "7_pipe"]

        # spacing for pipe so that it is not too cluttered
        def pipe_spacing_ok(x):
            if not pipe_xs:
                return True
            nearest = min(abs(x - px) for px in pipe_xs)
            return 6 <= nearest <= 10

        def pick_pipe_x():
            if pipe_xs:
                base = random.choice(pipe_xs)
                return clip(1, base + random.choice([-10, -9, -8, -7, -6, 6, 7, 8, 9, 10]), width - 2)
            return random.randint(1, width - 2)

        if random.random() < 0.2:
            if random.random() < 0.2:
                # add new element
                new_element = random.choice([
                    (random.randint(1, width - 2), "0_hole", random.randint(1, 6)),
                    (random.randint(1, width - 2), "1_platform", random.randint(3, 5), random.randint(3, height - 5), random.choice(["?", "X", "B"])),
                    (random.randint(1, width - 2), "2_enemy"),
                    (random.randint(1, width - 2), "3_coin", random.randint(2, height - 5)),
                    (random.randint(1, width - 2), "4_block", random.randint(2, height - 5), random.choice([True, False])),
                    (random.randint(1, width - 2), "5_qblock", random.randint(2, height - 5), random.choice([True, False])),
                    (random.randint(1, width - 2), "6_stairs", random.randint(1, height - 5), random.choice([-1, 1])),
                    (pick_pipe_x(), "7_pipe", random.randint(2, 4))
                ])
                heapq.heappush(new_genome, new_element)
            elif random.random() < 0.5 and len(new_genome) > 0:
                # remove a random element
                new_genome.pop(random.randint(0, len(new_genome) - 1))
                heapq.heapify(new_genome)
            elif len(new_genome) > 0:
                # edit a random element
                to_change = random.randint(0, len(new_genome) - 1)
                de = new_genome[to_change]
                new_de = de
                x = de[0]
                de_type = de[1]
                choice = random.random()
                if de_type == "4_block":
                    y = de[2]
                    breakable = de[3]
                    if choice < 0.33:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    elif choice < 0.66:
                        y = offset_by_upto(y, height / 3, min=2, max=height - 5)
                    else:
                        breakable = not de[3]
                    new_de = (x, de_type, y, breakable)
                elif de_type == "5_qblock":
                    y = de[2]
                    has_powerup = de[3]
                    if choice < 0.33:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    elif choice < 0.66:
                        y = offset_by_upto(y, height / 3, min=2, max=height - 5)
                    else:
                        has_powerup = not de[3]
                    new_de = (x, de_type, y, has_powerup)
                elif de_type == "3_coin":
                    y = de[2]
                    if choice < 0.5:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    else:
                        y = offset_by_upto(y, height / 3, min=2, max=height - 5)
                    new_de = (x, de_type, y)
                elif de_type == "7_pipe":
                    h = de[2]
                    if choice < 0.5:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    else:
                        h = offset_by_upto(h, 2, min=2, max=4)
                    new_de = (x, de_type, h)
                elif de_type == "0_hole":
                    w = de[2]
                    if choice < 0.5:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    else:
                        w = offset_by_upto(w, 4, min=1, max=width - 2)
                    new_de = (x, de_type, w)
                elif de_type == "6_stairs":
                    h = de[2]
                    dx = de[3]
                    if choice < 0.33:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    elif choice < 0.66:
                        h = offset_by_upto(h, 6, min=1, max=height - 5)
                    else:
                        dx = -dx
                    new_de = (x, de_type, h, dx)
                elif de_type == "1_platform":
                    w = de[2]
                    y = de[3]
                    madeof = de[4]
                    if choice < 0.25:
                        x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    elif choice < 0.5:
                        w = offset_by_upto(w, 4, min=3, max=5)
                    elif choice < 0.75:
                        y = offset_by_upto(y, height / 3, min=3, max=height - 5)
                    else:
                        madeof = random.choice(["?", "X", "B"])
                    new_de = (x, de_type, w, y, madeof)
                elif de_type == "2_enemy":
                    x = offset_by_upto(x, width / 8, min=1, max=width - 2)
                    new_de = (x, de_type)
                new_genome.pop(to_change)
                heapq.heappush(new_genome, new_de)
        enemy_count = sum(1 for de in new_genome if de[1] == "2_enemy")
        while enemy_count < 4:
            heapq.heappush(new_genome, (random.randint(1, width - 2), "2_enemy"))
            enemy_count += 1
        target_pipes = random.choice([2, 4])
        pipe_xs = [de[0] for de in new_genome if de[1] == "7_pipe"]
        attempts = 0
        while len(pipe_xs) < target_pipes and attempts < 20:
            x = pick_pipe_x()
            if pipe_spacing_ok(x):
                pipe_xs.append(x)
                heapq.heappush(new_genome, (x, "7_pipe", random.randint(2, 4)))
            attempts += 1
        heapq.heapify(new_genome)
        return new_genome

    def generate_children(self, other):
        # STUDENT How does this work?  Explain it in your writeup.
        if len(self.genome) == 0 and len(other.genome) == 0:
            return Individual_DE(self.genome), Individual_DE(other.genome)
        pa = random.randint(0, len(self.genome) - 1) if len(self.genome) > 0 else 0
        pb = random.randint(0, len(other.genome) - 1) if len(other.genome) > 0 else 0
        a_part = self.genome[:pa] if len(self.genome) > 0 else []
        b_part = other.genome[pb:] if len(other.genome) > 0 else []
        ga = a_part + b_part
        b_part = other.genome[:pb] if len(other.genome) > 0 else []
        a_part = self.genome[pa:] if len(self.genome) > 0 else []
        gb = b_part + a_part
        # do mutation
        return Individual_DE(self.mutate(ga)), Individual_DE(self.mutate(gb))

    # Apply the DEs to a base level.
    def to_level(self):
        if self._level is None:
            base = Individual_Grid.empty_individual().to_level()
            pipe_columns = []
            for de in sorted(self.genome, key=lambda de: (de[1], de[0], de)):
                # de: x, type, ...
                x = de[0]
                de_type = de[1]
                if de_type == "4_block":
                    y = de[2]
                    breakable = de[3]
                    base[y][x] = "B" if breakable else "X"
                elif de_type == "5_qblock":
                    y = de[2]
                    has_powerup = de[3]  # boolean
                    base[y][x] = "M" if has_powerup else "?"
                elif de_type == "3_coin":
                    y = de[2]
                    base[y][x] = "o"
                elif de_type == "7_pipe":
                    h = de[2]
                    h = min(h, 4)
                    if not pipe_columns or min(abs(x - px) for px in pipe_columns) >= 6:
                        base[height - h - 1][x] = "T"
                        for y in range(height - h, height):
                            base[y][x] = "|"
                        pipe_columns.append(x)
                elif de_type == "0_hole":
                    w = de[2]
                    for x2 in range(w):
                        base[height - 1][clip(1, x + x2, width - 2)] = "-"
                elif de_type == "6_stairs":
                    h = de[2]
                    dx = de[3]  # -1 or 1
                    for x2 in range(1, h + 1):
                        for y in range(x2 if dx == 1 else h - x2):
                            base[clip(0, height - y - 1, height - 1)][clip(1, x + x2, width - 2)] = "X"
                elif de_type == "1_platform":
                    w = de[2]
                    h = de[3]
                    madeof = de[4]  # from "?", "X", "B"
                    for x2 in range(w):
                        base[clip(0, height - h - 1, height - 1)][clip(1, x + x2, width - 2)] = madeof
                elif de_type == "2_enemy":
                    base[height - 2][x] = "E"
            # DE constraint cleanup to mirror grid rules.
            for y in range(height - 1):
                for x in range(width):
                    if base[y][x] in {"?", "M"} and y + 1 < height and base[y + 1][x] in {"X", "B", "?", "M", "T", "|"}:
                        base[y + 1][x] = "-"
            for y in range(height - 1):
                for x in range(width):
                    if base[y][x] == "o":
                        has_support = False
                        for dy in range(1, 5):
                            if y + dy < height and base[y + dy][x] in {"X", "B", "?", "M", "T", "|"}:
                                has_support = True
                                break
                        if not has_support:
                            base[y][x] = "-"
            self._level = base
        return self._level

    @classmethod
    def empty_individual(_cls):
        # STUDENT Maybe enhance this
        g = []
        return Individual_DE(g)

    @classmethod
    def random_individual(_cls):
        # STUDENT Maybe enhance this
        elt_count = random.randint(8, 128)
        g = [random.choice([
            (random.randint(1, width - 2), "0_hole", random.randint(1, 8)),
            (random.randint(1, width - 2), "1_platform", random.randint(1, 8), random.randint(0, height - 1), random.choice(["?", "X", "B"])),
            (random.randint(1, width - 2), "2_enemy"),
            (random.randint(1, width - 2), "3_coin", random.randint(0, height - 1)),
            (random.randint(1, width - 2), "4_block", random.randint(0, height - 1), random.choice([True, False])),
            (random.randint(1, width - 2), "5_qblock", random.randint(0, height - 1), random.choice([True, False])),
            (random.randint(1, width - 2), "6_stairs", random.randint(1, height - 4), random.choice([-1, 1])),
            (random.randint(1, width - 2), "7_pipe", random.randint(2, height - 4))
        ]) for i in range(elt_count)]
        return Individual_DE(g)


Individual = Individual_DE  # Switch to DE encoding.


def generate_successors(population):
    results = []
    # STUDENT Design and implement this
    # Hint: Call generate_children() on some individuals and fill up results.
    # Elitism plus tournament/roulette parent selection to build the next population.

    # fix no ending level bug
    if population and isinstance(population[0], Individual_Grid):
        for individual in population:
            individual.genome[height - 1][:] = ["X"] * width
            individual.genome[height - 2][0] = "m"
            individual.genome[7][-1] = "v"
            for row in range(8, 14):
                individual.genome[row][-1] = "f"
            for row in range(14, 16):
                individual.genome[row][-1] = "X"
    #
    pop_size = len(population)
    elite_count = max(1, int(pop_size * 0.1))
    elites = sorted(population, key=Individual.fitness, reverse=True)[:elite_count]
    results.extend(elites)

    fitnesses = [ind.fitness() for ind in population]
    min_fit = min(fitnesses) if fitnesses else 0
    offset = (-min_fit + 1e-6) if min_fit <= 0 else 0
    weights = [f + offset for f in fitnesses]

    def tournament_select():
        k = min(5, pop_size)
        contenders = random.sample(population, k)
        return max(contenders, key=Individual.fitness)

    def roulette_select():
        return random.choices(population, weights=weights, k=1)[0]

    tournament_target = elite_count + (pop_size - elite_count) // 2
    while len(results) < pop_size:
        if len(results) < tournament_target:
            parent_a = tournament_select()
            parent_b = tournament_select()
        else:
            parent_a = roulette_select()
            parent_b = roulette_select()
        if pop_size > 1 and parent_a is parent_b:
            parent_b = tournament_select() if random.random() < 0.5 else roulette_select()
        for child in parent_a.generate_children(parent_b):
            if len(results) >= pop_size:
                break
            results.append(child)
    return results


def ga():
    # STUDENT Feel free to play with this parameter
    pop_limit = 480
    # Code to parallelize some computations
    batches = os.cpu_count()
    if pop_limit % batches != 0:
        print("It's ideal if pop_limit divides evenly into " + str(batches) + " batches.")
    batch_size = int(math.ceil(pop_limit / batches))
    with mpool.Pool(processes=os.cpu_count()) as pool:
        init_time = time.time()
        # STUDENT (Optional) change population initialization
        population = [Individual.random_individual() if random.random() < 0.9
                      else Individual.empty_individual()
                      for _g in range(pop_limit)]
        # But leave this line alone; we have to reassign to population because we get a new population that has more cached stuff in it.
        population = pool.map(Individual.calculate_fitness,
                              population,
                              batch_size)
        init_done = time.time()
        print("Created and calculated initial population statistics in:", init_done - init_time, "seconds")
        generation = 0
        start = time.time()
        now = start
        print("Use ctrl-c to terminate this loop manually.")
        try:
            while True:
                now = time.time()
                # Print out statistics
                if generation > 0:
                    best = max(population, key=Individual.fitness)
                    print("Generation:", str(generation))
                    print("Max fitness:", str(best.fitness()))
                    print("Average generation time:", (now - start) / generation)
                    print("Net time:", now - start)
                    with open("levels/last.txt", 'w') as f:
                        for row in best.to_level():
                            f.write("".join(row) + "\n")
                generation += 1
                # STUDENT Determine stopping condition
                stop_condition = False
                if stop_condition:
                    break
                # STUDENT Also consider using FI-2POP as in the Sorenson & Pasquier paper
                gentime = time.time()
                next_population = generate_successors(population)
                gendone = time.time()
                print("Generated successors in:", gendone - gentime, "seconds")
                # Calculate fitness in batches in parallel
                next_population = pool.map(Individual.calculate_fitness,
                                           next_population,
                                           batch_size)
                popdone = time.time()
                print("Calculated fitnesses in:", popdone - gendone, "seconds")
                population = next_population
        except KeyboardInterrupt:
            pass
    return population


if __name__ == "__main__":
    final_gen = sorted(ga(), key=Individual.fitness, reverse=True)
    best = final_gen[0]
    print("Best fitness: " + str(best.fitness()))
    now = time.strftime("%m_%d_%H_%M_%S")
    # STUDENT You can change this if you want to blast out the whole generation, or ten random samples, or...
    for k in range(0, 10):
        with open("levels/" + now + "_" + str(k) + ".txt", 'w') as f:
            for row in final_gen[k].to_level():
                f.write("".join(row) + "\n")

from mosaic_paths import artifact, output_path

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import logsumexp


LETTERS = '0123456789abcdef'
PADDED = json.loads(artifact('mosaic-refined-glyph-padded.json').read_text())
LCD = json.loads(artifact('mosaic-lcd-binary-templates.json').read_text())
OLD = json.loads(artifact('mosaic-reconstruct-font-templates.json').read_text())
OBSERVED = np.load(artifact('mosaic-refined-target-rgb.npy')).astype(float)


def make_glyphs(model):
    glyphs = {}
    advances = {}
    for letter in LETTERS:
        if letter in PADDED:
            record = PADDED[letter]
            pixels = np.asarray(record['deficit_rgb'], dtype=float)
            advances[letter] = record['advance']
        else:
            width = 9
            if model.startswith('old'):
                deficit = np.asarray(OLD[letter], dtype=float)
                if model == 'old-scaled':
                    deficit *= np.repeat([1.16062529, 0.96819443, 1.07139149], 9)[:, None]
                ink = np.repeat(deficit[:, :, None], 3, axis=2)
            else:
                ink = 249-np.asarray(LCD[letter], dtype=float)
            pixels = np.zeros((27, width+2, 3))
            pixels[:, 1:width+1] = ink
            advances[letter] = width
        glyphs[letter] = pixels.reshape(3, 9, pixels.shape[1], 3).sum(axis=1).transpose(0, 2, 1).reshape(9, -1)
    if model == 'lcd-adjusted':
        for missing, references in [('e', 'ac'), ('7', '012345689')]:
            actual = []
            predicted = []
            for reference in references:
                actual.append(glyphs[reference].sum(axis=1))
                mask = 249-np.asarray(LCD[reference], dtype=float)
                predicted.append(mask.reshape(3, 9, mask.shape[1], 3).sum(axis=(1, 2)).reshape(9))
            actual = np.asarray(actual)
            predicted = np.asarray(predicted)
            denominator = np.sum(predicted**2, axis=0)
            gains = np.divide(np.sum(predicted*actual, axis=0), denominator,
                              out=np.ones(9), where=denominator > 0)
            glyphs[missing] *= gains[:, None]
    return glyphs, advances


def color_cost(deficits, cell_index, rounding, chroma_weight):
    colors = 249-deficits.reshape(3, 3)/81
    if rounding == 'floor':
        predicted = np.floor(colors+1e-9)
    elif rounding == 'round':
        predicted = np.floor(colors+0.5+1e-9)
    elif rounding == 'continuous':
        predicted = colors
    else:
        raise ValueError(rounding)
    residual = predicted-OBSERVED[:, cell_index, :]
    means = residual.mean(axis=1)
    chroma = residual-means[:, None]
    return float(np.sum(means**2)+chroma_weight*np.sum(chroma**2))


def build_graph(model, rounding, chroma_weight=1.0, origin=0, phase=0.0):
    glyphs, advances = make_glyphs(model)
    for letter, columns in glyphs.items():
        expanded = np.pad(columns, ((0, 0), (1, 1)))
        if phase >= 0:
            expanded[:, :-1] = (1-phase)*expanded[:, :-1]+phase*expanded[:, 1:]
        else:
            expanded[:, 1:] = (1+phase)*expanded[:, 1:]-phase*expanded[:, :-1]
        glyphs[letter] = expanded
    levels = [[(origin, tuple(np.zeros(18)))]]
    edge_levels = []
    for count in range(20):
        next_states = []
        state_indexes = {}
        edges = []
        for parent_index, (position, pending) in enumerate(levels[-1]):
            base_cell = max(0, (position-2)//9)
            for letter_index, letter in enumerate(LETTERS):
                width = advances[letter]
                endpoint = position+width
                remaining = 19-count
                if endpoint + remaining*5 > 183 or endpoint + remaining*10 < 172 or endpoint > 183:
                    continue
                new_base = max(0, (endpoint-2)//9)
                accumulators = np.zeros((4, 9))
                accumulators[:2] = np.asarray(pending).reshape(2, 9)
                columns = glyphs[letter]
                for glyph_cell in range(max(0, (position-2)//9), min(20, (endpoint+1)//9+1)):
                    left = max(0, 9*glyph_cell-(position-2))
                    right = min(columns.shape[1], 9*(glyph_cell+1)-(position-2))
                    if right > left:
                        accumulators[glyph_cell-base_cell] += columns[:, left:right].sum(axis=1)
                local_cost = 0.0
                for closed_cell in range(base_cell, min(new_base, 20)):
                    local_cost += color_cost(accumulators[closed_cell-base_cell], closed_cell, rounding, chroma_weight)
                next_partial = accumulators[new_base-base_cell:new_base-base_cell+2].reshape(-1)
                key = (endpoint, tuple(np.round(next_partial, 5)))
                if key not in state_indexes:
                    state_indexes[key] = len(next_states)
                    next_states.append((endpoint, tuple(next_partial)))
                edges.append((parent_index, state_indexes[key], letter_index, local_cost))
        levels.append(next_states)
        edge_levels.append(np.asarray(edges, dtype=float))
    terminal_costs = []
    for position, pending in levels[-1]:
        base_cell = max(0, (position-2)//9)
        accumulators = np.asarray(pending).reshape(2, 9)
        terminal_cost = 0.0
        for cell_index in range(base_cell, 20):
            offset = cell_index-base_cell
            values = accumulators[offset] if offset < 2 else np.zeros(9)
            terminal_cost += color_cost(values, cell_index, rounding, chroma_weight)
        terminal_costs.append(terminal_cost)
    return levels, edge_levels, np.asarray(terminal_costs)


def direct_score(model, rounding, chroma_weight, origin, phase, text):
    glyphs, advances = make_glyphs(model)
    canvas = np.zeros((9, 220))
    position = origin+10
    for letter in text:
        columns = np.pad(glyphs[letter], ((0, 0), (1, 1)))
        if phase >= 0:
            columns[:, :-1] = (1-phase)*columns[:, :-1]+phase*columns[:, 1:]
        else:
            columns[:, 1:] = (1+phase)*columns[:, 1:]-phase*columns[:, :-1]
        canvas[:, position-2:position-2+columns.shape[1]] += columns
        position += advances[letter]
    cost = sum(color_cost(canvas[:, 10+cell*9:19+cell*9].sum(axis=1), cell, rounding, chroma_weight)
               for cell in range(20))
    return cost


def messages(graph, sigma, conditioned=None):
    levels, edge_levels, terminal_cost = graph
    denominator = 2*sigma**2
    forward = [np.zeros(1)]
    for count, edges in enumerate(edge_levels):
        parents = edges[:, 0].astype(int)
        children = edges[:, 1].astype(int)
        local_logs = -edges[:, 3]/denominator
        if conditioned and count == conditioned[0]:
            local_logs = np.where(edges[:, 2] == conditioned[1], local_logs, -np.inf)
        next_forward = np.full(len(levels[count+1]), -np.inf)
        np.logaddexp.at(next_forward, children, forward[-1][parents]+local_logs)
        forward.append(next_forward)
    log_partition = float(logsumexp(forward[-1]-terminal_cost/denominator))
    backward = [-terminal_cost/denominator]
    marginals = np.zeros((20, 16))
    for count in range(19, -1, -1):
        edges = edge_levels[count]
        parents = edges[:, 0].astype(int)
        children = edges[:, 1].astype(int)
        letters = edges[:, 2].astype(int)
        local_logs = -edges[:, 3]/denominator
        if conditioned and count == conditioned[0]:
            local_logs = np.where(edges[:, 2] == conditioned[1], local_logs, -np.inf)
        residual_logs = local_logs+backward[-1][children]
        full_logs = forward[count][parents]+residual_logs
        for letter_index in range(16):
            marginals[count, letter_index] = np.exp(logsumexp(full_logs[letters == letter_index])-log_partition)
        previous_backward = np.full(len(levels[count]), -np.inf)
        np.logaddexp.at(previous_backward, parents, residual_logs)
        backward.append(previous_backward)
    if not np.allclose(marginals.sum(axis=1), 1, atol=1e-7):
        raise RuntimeError('Marginal normalization failed')
    return marginals, log_partition, forward, backward[::-1]


def minimum_path(graph):
    levels, edge_levels, terminal_cost = graph
    costs = np.zeros(1)
    previous_levels = []
    for count, edges in enumerate(edge_levels):
        next_costs = np.full(len(levels[count+1]), np.inf)
        previous = {}
        for parent, child, letter, local_cost in edges:
            parent_index, child_index, letter_index = int(parent), int(child), int(letter)
            candidate = costs[parent_index]+local_cost
            if candidate < next_costs[child_index]:
                next_costs[child_index] = candidate
                previous[child_index] = (parent_index, letter_index)
        previous_levels.append(previous)
        costs = next_costs
    index = int(np.argmin(costs+terminal_cost))
    score = float(costs[index]+terminal_cost[index])
    text = ''
    for previous in previous_levels[::-1]:
        index, letter_index = previous[index]
        text = LETTERS[letter_index]+text
    return text, score


def joint_probabilities(graph, sigma, left_position, right_position, base_messages):
    levels, edge_levels, terminal_cost = graph
    marginals, log_partition, forward, backward = base_messages
    denominator = 2*sigma**2
    joint = np.zeros((16, 16))
    for first_letter in range(16):
        if marginals[left_position, first_letter] == 0.0:
            continue
        current = forward[left_position].copy()
        for count in range(left_position, right_position+1):
            edges = edge_levels[count]
            parents = edges[:, 0].astype(int)
            children = edges[:, 1].astype(int)
            letters = edges[:, 2].astype(int)
            local_logs = -edges[:, 3]/denominator
            if count == left_position:
                local_logs = np.where(letters == first_letter, local_logs, -np.inf)
            next_forward = np.full(len(levels[count+1]), -np.inf)
            np.logaddexp.at(next_forward, children, current[parents]+local_logs)
            if count == right_position:
                full_logs = current[parents]+local_logs+backward[count+1][children]
                for second_letter in range(16):
                    joint[first_letter, second_letter] = np.exp(logsumexp(full_logs[letters == second_letter])-log_partition)
            current = next_forward
    if not np.allclose(joint.sum(axis=1), marginals[left_position], atol=1e-8):
        raise RuntimeError('Joint row marginals inconsistent')
    if not np.allclose(joint.sum(axis=0), marginals[right_position], atol=1e-8):
        raise RuntimeError('Joint column marginals inconsistent')
    return joint


def print_summary(marginals):
    for position, row in enumerate(marginals, 1):
        ranked = np.argsort(-row)
        print(position, ' '.join(f'{LETTERS[index]}:{row[index]*100:.1f}%' for index in ranked[:4]), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--models', nargs='+', default=['lcd', 'lcd-adjusted', 'old-raw', 'old-scaled'])
    parser.add_argument('--rounding', nargs='+', default=['floor', 'round'])
    parser.add_argument('--sigmas', nargs='+', type=float, default=[0.75, 1.5, 2.5])
    parser.add_argument('--joint', action='store_true')
    parser.add_argument('--chroma-weight', type=float, default=1.0)
    parser.add_argument('--origin', type=int, default=0)
    parser.add_argument('--phases', nargs='+', type=float, default=[0.0])
    parser.add_argument('--output', default=str(output_path('mosaic-refined-inference-results.json')))
    arguments = parser.parse_args()
    results = []
    for model in arguments.models:
        for rounding in arguments.rounding:
            for phase in arguments.phases:
                graph = build_graph(model, rounding, arguments.chroma_weight, arguments.origin, phase)
                best_text, best_cost = minimum_path(graph)
                direct_cost = direct_score(model, rounding, arguments.chroma_weight, arguments.origin, phase, best_text)
                if not np.isclose(direct_cost, best_cost, atol=1e-7):
                    raise RuntimeError(f'Graph/direct score mismatch: {best_cost} vs {direct_cost}')
                print('MODEL', model, rounding, 'phase', phase, 'states', len(graph[0][-1]), 'BEST', best_text, best_cost, flush=True)
                for sigma in arguments.sigmas:
                    record = {'model': model, 'rounding': rounding, 'phase': phase, 'sigma': sigma,
                              'best_text': best_text, 'best_cost': best_cost}
                    base = messages(graph, sigma)
                    record['marginals'] = base[0].tolist()
                    record['log_partition'] = base[1]
                    print('SIGMA', sigma, flush=True)
                    print_summary(base[0])
                    if arguments.joint:
                        record['joint_1_8'] = joint_probabilities(graph, sigma, 0, 7, base).tolist()
                        record['joint_1_2'] = joint_probabilities(graph, sigma, 0, 1, base).tolist()
                        print('PAIR 1/8', {LETTERS[left]+LETTERS[right]: round(record['joint_1_8'][left][right]*100, 2)
                                           for left in range(16) for right in range(16)
                                           if record['joint_1_8'][left][right] > 0.01}, flush=True)
                    results.append(record)
                    Path(arguments.output).write_text(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()

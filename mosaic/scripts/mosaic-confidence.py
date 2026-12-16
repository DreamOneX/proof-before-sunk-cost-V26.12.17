from mosaic_paths import artifact, output_path, source

import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.special import logsumexp


LETTERS = '0123456789abcdef'
MEASURED = json.loads(source('legacy-glyph-templates.json').read_text())
FONTS = json.loads(artifact('mosaic-reconstruct-font-templates.json').read_text())
IMAGE = np.asarray(Image.open(source('legacy-628x95.png')).convert('RGB'), dtype=float)
OBSERVED = np.array([
    [np.median(IMAGE[top+2:top+7, left+2:left+7].mean(axis=2))
     for left in range(423, 603, 9)]
    for top in [29, 38, 47]
])
TARGET = 249 - OBSERVED


def glyph_columns(model):
    glyphs = {}
    gains = np.array([1.16062529, 0.96819443, 1.07139149])
    if model == 'raw':
        gains = np.ones(3)
    for letter in LETTERS:
        samples = MEASURED[letter]
        if samples:
            pixels = np.mean([sample['pixels'] for sample in samples], axis=0)
        else:
            pixels = np.asarray(FONTS[letter]) * np.repeat(gains, 9)[:, None]
        glyphs[letter] = pixels.reshape(3, 9, -1).sum(axis=1) / 81
    return glyphs


def build_graph(glyphs):
    levels = [[(0, (0.0, 0.0, 0.0))]]
    edges = []
    for count in range(20):
        child_keys = {}
        child_states = []
        edge_rows = []
        for parent_index, (position, partial) in enumerate(levels[-1]):
            for letter_index, letter in enumerate(LETTERS):
                columns = glyphs[letter]
                width = columns.shape[1]
                endpoint = position + width
                remaining = 19 - count
                if endpoint + remaining * 5 > 183 or endpoint + remaining * 10 < 172 or endpoint > 183:
                    continue
                cell_index = position // 9
                available = 9 - position % 9
                local_cost = 0.0
                if width < available:
                    next_partial = np.asarray(partial) + columns.sum(axis=1)
                else:
                    if cell_index >= 20:
                        continue
                    filled = np.asarray(partial) + columns[:, :available].sum(axis=1)
                    local_cost += float(np.sum((filled - TARGET[:, cell_index]) ** 2))
                    next_partial = columns[:, available:].sum(axis=1)
                    if width - available >= 9:
                        if cell_index + 1 >= 20:
                            continue
                        local_cost += float(np.sum((next_partial - TARGET[:, cell_index+1]) ** 2))
                        next_partial = np.zeros(3)
                next_partial = tuple(float(value) for value in next_partial)
                key = (endpoint, tuple(round(value, 6) for value in next_partial))
                if key not in child_keys:
                    child_keys[key] = len(child_states)
                    child_states.append((endpoint, next_partial))
                edge_rows.append((parent_index, child_keys[key], letter_index, local_cost))
        levels.append(child_states)
        edges.append(np.asarray(edge_rows, dtype=float))
    terminal_cost = np.array([
        np.sum((np.asarray(partial)-TARGET[:, 19])**2) if position < 180 else 0.0
        for position, partial in levels[-1]
    ])
    return levels, edges, terminal_cost


def probabilities(graph, sigma):
    levels, edges, terminal_cost = graph
    forward = [np.zeros(1)]
    denominator = 2 * sigma**2
    for count, edge_array in enumerate(edges):
        parents = edge_array[:, 0].astype(int)
        children = edge_array[:, 1].astype(int)
        local_logs = -edge_array[:, 3] / denominator
        next_forward = np.full(len(levels[count+1]), -np.inf)
        np.logaddexp.at(next_forward, children, forward[-1][parents]+local_logs)
        forward.append(next_forward)
    log_partition = logsumexp(forward[-1]-terminal_cost/denominator)
    backward = -terminal_cost/denominator
    marginals = np.zeros((20, len(LETTERS)))
    for count in range(19, -1, -1):
        edge_array = edges[count]
        parents = edge_array[:, 0].astype(int)
        children = edge_array[:, 1].astype(int)
        letters = edge_array[:, 2].astype(int)
        remaining_logs = -edge_array[:, 3]/denominator + backward[children]
        complete_logs = forward[count][parents] + remaining_logs
        for letter_index in range(len(LETTERS)):
            marginals[count, letter_index] = np.exp(logsumexp(complete_logs[letters == letter_index])-log_partition)
        previous_backward = np.full(len(levels[count]), -np.inf)
        np.logaddexp.at(previous_backward, parents, remaining_logs)
        backward = previous_backward
    if not np.allclose(marginals.sum(axis=1), 1.0, atol=1e-8):
        raise RuntimeError('Marginal probabilities do not sum to one')
    return marginals, float(log_partition)


def main():
    outputs = {}
    for model in ['raw', 'scaled']:
        graph = build_graph(glyph_columns(model))
        print('graph', model, len(graph[0][-1]), 'terminal states', flush=True)
        for sigma in [1.5, 2.5, 3.5]:
            marginals, partition = probabilities(graph, sigma)
            outputs[f'{model}-{sigma}'] = {'probabilities': marginals.tolist(), 'log_partition': partition}
    central = (np.asarray(outputs['raw-2.5']['probabilities'])+np.asarray(outputs['scaled-2.5']['probabilities']))/2
    scenarios = np.array([record['probabilities'] for record in outputs.values()])
    rows = []
    for index, row in enumerate(central):
        ranked = np.argsort(-row)
        summary = []
        for letter_index in ranked[:5]:
            summary.append({
                'character': LETTERS[letter_index], 'support': float(row[letter_index]),
                'scenario_min': float(scenarios[:, index, letter_index].min()),
                'scenario_max': float(scenarios[:, index, letter_index].max()),
            })
        rows.append(summary)
        print(index+1, ' | '.join(
            f"{entry['character']} {entry['support']*100:.2f}% ({entry['scenario_min']*100:.1f}..{entry['scenario_max']*100:.1f}%)"
            for entry in summary[:4]), flush=True)
    result = {'assumptions': {'central_sigma': 2.5, 'sigma_sensitivity': [1.5, 2.5, 3.5],
                              'models': ['raw', 'scaled'], 'model_weights': [0.5, 0.5],
                              'origin_x': 423, 'grid_size': 9, 'character_count': 20},
              'central': central.tolist(), 'summaries': rows, 'scenarios': outputs}
    output_path('mosaic-confidence-results.json').write_text(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

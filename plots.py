import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter

SOURCE = Path('experiment_output.txt')
FIG = Path('figures')

INK, INK2, GRID = '#191919', '#666666', '#e3e3e3'
SERIES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac']
RAMP = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e']
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.edgecolor': INK2, 'axes.labelcolor': INK,
    'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6, 'legend.frameon': False,
    'savefig.dpi': 200, 'savefig.bbox': 'tight'})


def read_output(path):
    data = path.read_bytes()
    encodings = ['utf-16'] if data[:2] in (b'\xff\xfe', b'\xfe\xff') else ['utf-8-sig', 'cp1251']
    for enc in encodings:
        try:
            text = data.decode(enc)
        except UnicodeDecodeError:
            continue
        if 'Перехідний період' in text:
            return text.splitlines()
    raise SystemExit(f'{path}: не вдалося прочитати вивід experiment.py')


def comma(v, digits):
    return f'{v:.{digits}f}'.replace('.', ',')


def grid_table(lines, step):
    start = next(i for i, l in enumerate(lines)
                 if l.startswith(f'Ефективність, г.о./мкс / кількість прогонів (крок {step}'))
    t2 = [float(v) for v in lines[start + 1].split('\t')[1:]]
    t1, values = [], []
    for l in lines[start + 2:]:
        if l.startswith('Найкраща'):
            break
        parts = l.split('\t')
        t1.append(float(parts[0]))
        values.append([float(cell.split('/')[0]) for cell in parts[1:]])
    return t1, t2, values


def transient(lines):
    rows = []
    for line in lines[1:]:
        parts = line.split('\t')
        if not parts[0].isdigit():
            break
        rows.append([float(p) for p in parts])
    period = int(re.search(r'Перехідний період, мкс: (\d+)', '\n'.join(lines)).group(1))
    fig, ax = plt.subplots(figsize=(6.3, 3.4))
    styles = ['-', '--', '-.', ':', (0, (5, 1, 1, 1))]
    for i in range(len(rows[0]) - 1):
        ax.plot([r[0] for r in rows], [r[i + 1] for r in rows], color=SERIES[i % 5], lw=1.6,
                ls=styles[i % 5], label=f'Прогін {i + 1}')
    ax.axvline(period, color=INK2, lw=1, ls='--')
    ax.annotate(f'T = {period} мкс', xy=(period, 7.0), xytext=(period + 150, 7.0), color=INK, fontsize=9)
    ax.set_xlabel('Час моделювання t, мкс')
    ax.set_ylabel('Ефективність y(t), г.о./мкс')
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: comma(v, 1)))
    ax.set_xlim(0, rows[-1][0])
    ax.legend(ncol=5, loc='lower center', bbox_to_anchor=(0.5, 1.0), fontsize=9, handlelength=2.6)
    fig.savefig(FIG / 'fig4_1_transient.png')
    plt.close(fig)


def heatmap(lines, step, name):
    t1, t2, values = grid_table(lines, step)
    flat = [v for row in values for v in row]
    lo, hi = min(flat), max(flat)
    fig, ax = plt.subplots(figsize=(6.3, 0.42 * len(t1) + 1.3))
    image = ax.imshow(values, cmap=LinearSegmentedColormap.from_list('blue', RAMP), aspect='auto',
                      origin='lower', vmin=lo, vmax=hi)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(range(len(t2)), [comma(v, 2) for v in t2])
    ax.set_yticks(range(len(t1)), [comma(v, 2) for v in t1])
    ax.set_xlabel('Час передачі лінією 2, t₂, мкс')
    ax.set_ylabel('Час передачі лінією 1, t₁, мкс')
    for i, row in enumerate(values):
        for j, v in enumerate(row):
            ax.text(j, i, comma(v, 3), ha='center', va='center', fontsize=7,
                    color='white' if (v - lo) / (hi - lo) > 0.55 else INK,
                    fontweight='bold' if v == hi else 'normal')
            if v == hi:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, ec='#f47230', lw=2.2))
    bar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.02)
    bar.set_label('Ефективність, г.о./мкс')
    bar.ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: comma(v, 1)))
    bar.outline.set_visible(False)
    fig.savefig(FIG / name)
    plt.close(fig)


def sections(lines):
    t1, t2, values = grid_table(lines, '0.25')
    best = re.findall(r'Найкраща точка: t1 = ([\d.]+), t2 = ([\d.]+)', '\n'.join(lines))[-1]
    b1, b2 = float(best[0]), float(best[1])
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.9), sharey=True)
    col = t2.index(b2)
    axes[0].plot(t1, [row[col] for row in values], color=SERIES[0], lw=2, marker='o', ms=4)
    axes[0].set_xlabel(f't₁, мкс (t₂ = {comma(b2, 2)} мкс)')
    axes[0].set_ylabel('Ефективність, г.о./мкс')
    axes[1].plot(t2, values[t1.index(b1)], color=SERIES[0], lw=2, marker='o', ms=4)
    axes[1].set_xlabel(f't₂, мкс (t₁ = {comma(b1, 2)} мкс)')
    for ax, x in ((axes[0], b1), (axes[1], b2)):
        ax.axvline(x, color=INK2, lw=1, ls='--')
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: comma(v, 2)))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: comma(v, 1)))
    fig.tight_layout()
    fig.savefig(FIG / 'fig4_3_sections.png')
    plt.close(fig)


if __name__ == '__main__':
    FIG.mkdir(exist_ok=True)
    out = read_output(SOURCE)
    transient(out)
    heatmap(out, '0.25', 'fig4_2_grid_fine.png')
    sections(out)
    print('Рисунки збережено в', FIG.resolve())

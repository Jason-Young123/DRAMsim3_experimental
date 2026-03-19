import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go


# =========================
# 用户参数
# =========================
epoch_temp_csv = "../outdir/dramsim3epoch_temp.csv"
final_temp_csv = "../outdir/dramsim3final_temp.csv"   # 可选，不存在也没关系
output_html = "hbm_3d_temp_evolution.html"

# 每隔多少个 epoch 取一帧；如果 epoch 太多，可以调大一些，比如 5 / 10
frame_stride = 1

# 显示时层与层之间的间距（仅用于可视化，不代表真实物理厚度）
display_gap = 1.2

# 是否把 y 轴翻转成更接近 2D 热图常见方向
reverse_y = True


# =========================
# 工具函数
# =========================
def build_layer_grid(df_layer, x_vals, y_vals, value_col="temperature"):
    """
    将单层数据变成规则网格。
    返回:
        X, Y, T
    其中 T.shape = (len(y_vals), len(x_vals))
    """
    pivot = df_layer.pivot_table(
        index="y",
        columns="x",
        values=value_col,
        aggfunc="mean"
    )

    pivot = pivot.reindex(index=y_vals, columns=x_vals)
    T = pivot.to_numpy(dtype=float)

    X, Y = np.meshgrid(x_vals, y_vals)
    return X, Y, T


def make_surface_trace(X, Y, T, z_display, layer_label, cmin, cmax, showscale=False):
    """
    为单层生成一个 Surface trace。
    """
    Z = np.full_like(T, fill_value=z_display, dtype=float)

    return go.Surface(
        x=X,
        y=Y,
        z=Z,
        surfacecolor=T,
        cmin=cmin,
        cmax=cmax,
        colorscale="Turbo",
        showscale=showscale,
        colorbar=dict(
            title="Temperature (°C)",
            len=0.75
        ) if showscale else None,
        hovertemplate=(
            f"Layer: {layer_label}<br>"
            "x=%{x}<br>"
            "y=%{y}<br>"
            "T=%{surfacecolor:.2f} °C<br>"
            "<extra></extra>"
        ),
        name=f"Layer {layer_label}",
        opacity=0.95,
    )


def build_frame(df_epoch, x_vals, y_vals, z_layers_sorted, cmin, cmax, rank_idx=0):
    """
    构造某个 epoch 的所有层 surface。
    """
    traces = []

    # 若文件中有多个 rank/channel，可先固定一个；通常随机测试可能只有一个
    if "rank_channel_index" in df_epoch.columns:
        df_epoch = df_epoch[df_epoch["rank_channel_index"] == rank_idx]

    for disp_idx, z_phy in enumerate(z_layers_sorted):
        sub = df_epoch[df_epoch["z"] == z_phy].copy()
        X, Y, T = build_layer_grid(sub, x_vals, y_vals, value_col="temperature")

        z_display = disp_idx * display_gap
        traces.append(
            make_surface_trace(
                X, Y, T, z_display, layer_label=str(z_phy),
                cmin=cmin, cmax=cmax,
                showscale=(disp_idx == len(z_layers_sorted) - 1)
            )
        )

    return traces


# =========================
# 读取数据
# =========================
if not os.path.exists(epoch_temp_csv):
    raise FileNotFoundError(f"找不到 {epoch_temp_csv}")

df = pd.read_csv(epoch_temp_csv)

required_cols = {"x", "y", "z", "temperature", "epoch"}
missing = required_cols - set(df.columns)
if missing:
    raise ValueError(f"epoch_temp.csv 缺少必要列: {missing}")

# 固定一个 rank/channel；若你的输出里只有一个，这一步不会有影响
rank_idx = 0
if "rank_channel_index" in df.columns:
    rank_values = sorted(df["rank_channel_index"].dropna().unique())
    rank_idx = rank_values[0]
    df = df[df["rank_channel_index"] == rank_idx].copy()

# 排序
z_layers_sorted = sorted(df["z"].dropna().unique())
epochs_all = sorted(df["epoch"].dropna().unique())
epochs = epochs_all[::frame_stride]

if len(z_layers_sorted) != 5:
    print(f"[警告] 当前检测到 {len(z_layers_sorted)} 个层号: {z_layers_sorted}，并非严格 1+4 层。代码仍会继续。")

x_vals = np.sort(df["x"].dropna().unique())
y_vals = np.sort(df["y"].dropna().unique())
if reverse_y:
    y_vals = y_vals[::-1]

# 统一色标范围，保证各帧可比较
tmin = float(df["temperature"].min())
tmax = float(df["temperature"].max())

# 尝试读取 final_temp.csv，用于给标题补充说明；不是必须
has_final = os.path.exists(final_temp_csv)
df_final = None
if has_final:
    df_final = pd.read_csv(final_temp_csv)


# =========================
# 初始帧
# =========================
df0 = df[df["epoch"] == epochs[0]].copy()
init_traces = build_frame(df0, x_vals, y_vals, z_layers_sorted, tmin, tmax, rank_idx=rank_idx)

# =========================
# 动画帧
# =========================
frames = []
for ep in epochs:
    df_ep = df[df["epoch"] == ep].copy()
    frame_traces = build_frame(df_ep, x_vals, y_vals, z_layers_sorted, tmin, tmax, rank_idx=rank_idx)
    frames.append(
        go.Frame(
            data=frame_traces,
            name=str(ep)
        )
    )

# =========================
# Slider
# =========================
slider_steps = []
for ep in epochs:
    slider_steps.append(
        {
            "method": "animate",
            "label": f"{ep}",
            "args": [
                [str(ep)],
                {
                    "mode": "immediate",
                    "frame": {"duration": 250, "redraw": True},
                    "transition": {"duration": 0},
                },
            ],
        }
    )


if has_final:
    # 构造最后一帧的数据，注意 final_temp.csv 通常没有 epoch 列，手动指定一个标识名
    final_frame_traces = build_frame(df_final, x_vals, y_vals, z_layers_sorted, tmin, tmax, rank_idx=rank_idx)
    frames.append(
        go.Frame(
            data=final_frame_traces,
            name="SteadyState" # 给这一帧起个特殊名字
        )
    )
    # 在 Slider 中增加一个对应的步骤
    slider_steps.append({
        "method": "animate",
        "label": "SteadyState",
        "args": [["SteadyState"], {
            "mode": "immediate",
            "frame": {"duration": 500, "redraw": True},
            "transition": {"duration": 0},
        }]
    })


sliders = [
    {
        "active": 0,
        "currentvalue": {"prefix": "Epoch: "},
        "pad": {"t": 30},
        "steps": slider_steps,
    }
]

# =========================
# 按钮
# =========================
updatemenus = [
    {
        "type": "buttons",
        "showactive": False,
        "x": 0.0,
        "y": 1.12,
        "xanchor": "left",
        "yanchor": "top",
        "buttons": [
            {
                "label": "Play",
                "method": "animate",
                "args": [
                    None,
                    {
                        "frame": {"duration": 300, "redraw": True},
                        "transition": {"duration": 0},
                        "fromcurrent": True,
                        "mode": "immediate",
                    },
                ],
            },
            {
                "label": "Pause",
                "method": "animate",
                "args": [
                    [None],
                    {
                        "frame": {"duration": 0, "redraw": False},
                        "transition": {"duration": 0},
                        "mode": "immediate",
                    },
                ],
            },
        ],
    }
]

# =========================
# 图对象
# =========================
layer_tickvals = [i * display_gap for i in range(len(z_layers_sorted))]
layer_ticktext = [f"z={z}" for z in z_layers_sorted]

fig = go.Figure(
    data=init_traces,
    frames=frames
)

title = "HBM 3D Temperature Evolution"
if has_final:
    title += " (from epoch_temp.csv; final_temp.csv available)"

fig.update_layout(
    title=title,
    width=1100,
    height=850,
    scene=dict(
        xaxis=dict(title="x"),
        yaxis=dict(title="y"),
        zaxis=dict(
            title="Displayed Layer",
            tickvals=layer_tickvals,
            ticktext=layer_ticktext,
        ),
        aspectmode="manual",
        aspectratio=dict(x=1.0, y=1.0, z=0.7),
        camera=dict(
            eye=dict(x=1.7, y=1.6, z=1.2)
        ),
    ),
    margin=dict(l=10, r=10, t=60, b=10),
    sliders=sliders,
    updatemenus=updatemenus,
)

fig.write_html(output_html)
print(f"已保存到: {output_html}")
fig.show()

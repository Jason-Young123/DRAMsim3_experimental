import pandas as pd
import matplotlib.pyplot as plt

# 必须在导入 pyplot 后立即设置，确保服务器环境不报错
import matplotlib
matplotlib.use('Agg') 

df = pd.read_csv("../outdir/dramsim3final_temp.csv")

layers = sorted(df["z"].unique())

for z in layers:
    sub = df[df["z"] == z].copy()
    pivot = sub.pivot_table(index="y", columns="x", values="temperature", aggfunc="mean")

    plt.figure(figsize=(6, 5))
    plt.imshow(pivot.sort_index(ascending=False), aspect="auto")
    plt.colorbar(label="Temperature (C)")
    plt.title(f"Final Temperature Map - Layer z={z}")
    plt.xlabel("x")
    plt.ylabel("y")
    plt.tight_layout()
    
    # 将原本的 plt.show() 改为保存，文件名按层号区分
    plt.savefig(f"final_temp_layer_z{z}.png")
    plt.close() # 习惯性关闭，防止内存占用

print("图片已保存为 final_temp_layer_z*.png")

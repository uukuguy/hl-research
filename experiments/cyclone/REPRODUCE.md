# 复算两项实验

## 不训练，离线重算跨年测试

进入本目录，使用 Node 18 以上。第一项在 4,021 个起报时刻执行两版路径函数，核对每个时效距离和转向次数。第二项重算 34 种单项归零的事后影响。前两项只需本目录，哈希校验还需同仓库的选例函数。

```sh
node test_paths.mjs
node ablate.mjs
sha256sum -c FREEZE.sha256
python intervention.py
```

[观察档案](starts.json.gz)每行包含起报时刻、风暴标识、过去五个位置、未来参考和对照网络输出。所有位置以纬度、经度排列。空值代表事后资料缺失。神经网络轨迹显示时四舍五入到六位小数，原测量用未舍入数据。选中时间窗后，网页仅把历史位置和年内日序交给独立程序。

## 从头学习路径公式

Python 3.12、NumPy 2.5.5、PyTorch 2.9.1 CPU、单线程，Node 用于独立执行。下载 [西北太平洋 CSV](https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.WP.list.v04r01.csv) 到工作目录，命名为 WP.csv。NOAA 会更新同一链接。文件摘要和分组以 [tracks.py](tracks.py) 为准，变化后只能作为新实验。预训练输入的 26,013 个窗口有重叠。

```sh
work=/path/to/working-directory
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python tracks.py "$work/WP.csv" "$work"
python mentor.py "$work"
python write_path.py "$work"
python revise.py "$work"
python verify.py "$work" --part dev
python verify.py "$work" --part dev --revision
python verify.py "$work" --part test
python verify.py "$work" --part test --revision
python catalog.py "$work"
```

学习脚本默认逐项核对封存的代码及系数，使用其他数学库可能产生浮点差异。用于展示的[地图](earth.jpg)取自 [Natural Earth II 1:50m](https://naturalearth.s3.amazonaws.com/50m_raster/NE2_50M_SR_W.zip)，原始包 SHA-256 为 `7e0e07089b699a3cccad98dd1b2446390d8e3f8c5006359d477a329cebcafaa9`。GDAL 3.10.3 处理解压后的栅格，生成 4,320 × 2,160、双线性采样、质量 90 的 JPEG。浏览器按当前风暴位置做等距方位投影。地图只参与显示。

## 单独运行 WeatherNext Cyclones Mini

另建环境，使用 [WeatherNext 源码](https://github.com/google-deepmind/weathernext/tree/fc3087ec614e1194878745205283b46a1ce50430) 与 [gdm-xarray-jax 0.1.1](https://github.com/google-deepmind/xarray_jax/tree/v0.1.1)。将含 `weathernext` 包的目录加入 PYTHONPATH。本次 CPU 推理使用 Python 3.12、JAX 与 jaxlib 0.12.2、dm-haiku 0.0.17、NumPy 2.6.0、SciPy 1.18.1、xarray 2026.2.0、netCDF4 1.7.6、h5netcdf 1.9.0。推理时 pandas 3.1.2，跟踪器使用 pandas 2.3.3，因上游调用了已移除的 `errors="ignore"`。

将 [官方参数](https://storage.googleapis.com/dm_graphcast/weathernext2/params/WeatherNextCyclones_Mini_%3C2024.npz)、[HRES 示例场](https://storage.googleapis.com/dm_graphcast/weathernext2/dataset/source-hres_forecast_init-2024-10-07%2000%3A00%3A00_res-1.0_levels-13_steps-20.nc) 与 [全球 IBTrACS](https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/netcdf/IBTrACS.ALL.v04r01.nc) 分别存为 `mini.npz`、`input.nc`、`obs.nc`。各自的摘要写在 [mini.py](mini.py) 和 [track.py](track.py)。

```sh
weather=/path/to/weather-files
export JAX_PLATFORMS=cpu OMP_NUM_THREADS=1 XLA_PYTHON_CLIENT_PREALLOCATE=false
python mini.py "$weather" --sample 0
# Use the pandas 2.3.3 environment for tracking.
python track.py "$weather" --sample 0 --steps 20
python global_case.py "$weather"
```

原始气象场和权重不随仓库分发。核对 [global.json](global.json) 可直接检查预测位置、参考位置、漏报和配对分母。上游模型及数据来源详见 [DATA.txt](DATA.txt)。

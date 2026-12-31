# 夜航 · Night Shift

[播放 10 秒短片](https://adamjy11.github.io/blender-boat/) · [查看剧照](NightShift.jpg) · [下载 Blender 场景](https://github.com/adamjy11/blender-boat/raw/main/NightShift.blend)

低机位的夜海上，一艘作业船随涌浪起伏。船尾吊臂转向，海鸟从桅杆上方掠过，两处灯影在波峰间拉长、断开。

以 [rain（学习中～）的原帖](https://xhslink.com/o/4uVfOKK7BuN) 为构图和动态参考。借鉴 [arjun988/blender-skills](https://github.com/arjun988/blender-skills) 的参考画面匹配流程，在 Blender 中重新建模、设置材质与动画。保留夜海段，省去原帖白模开场。船体尺寸、设备细节、鸟群路线和波形为本场景独立设计。仓库不含原视频、封面或原声。

## 文件

| 文件 | 内容 |
| --- | --- |
| NightShift.mp4 | 1080 × 1920，24 fps，240 帧，无声 H.264 |
| NightShift.blend | 完整 Cycles 工程，含镜头、灯光、海面、鸟群与船体 |
| public/models/NightShift.glb | 静态船只，包含船壳贴图和简化 PBR 材质。没有海面、动画和灯光 |
| blender/reference.md | 参考镜头、配色与动作分析 |
| blender/build.py | 建模与动画脚本，运行会覆盖同名工程 |
| blender/render.py | 渲染序列，自动跳过已完成的帧 |
| blender/encode.sh | 编码 MP4 和提取剧照 |

## 编辑

建议用 Blender 5.2.2 LTS 或兼容版本打开工程，按数字键盘 0 查看摄影机视角。Vessel 集合里的 Rig_Trawler 控制船身，Rig_Derrick 控制吊臂。Sound 集合的 SM_Strait 用八组正弦和余弦形态键叠加推进波面，海面网格按当前镜头覆盖范围布置。更换大角度机位时需要扩展海面。Practical lights 集合中的 SM_Aerosol 控制锥形雾束。工程内使用程序化材质，不需要外部贴图。

以下命令在项目根目录执行。重建时请先另存手工编辑的工程。渲染脚本默认使用 Apple Metal，其他设备回退到 CPU。修改工程后请使用空的 _qa/frames 目录，避免续用旧帧。

```sh
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
"$BLENDER" -b --factory-startup --python-exit-code 1 -P blender/build.py
"$BLENDER" -b --factory-startup NightShift.blend --python-exit-code 1 -P blender/render.py
sh blender/encode.sh
```

## 船模检查与导出

设置 QA_SCRIPTS 指向本机 blender-asset-qa 技能中包含 qa_check.py 和 review_shots.py 的 scripts 目录。运行 npm run blender:qa 检查几何并输出四视角实体和线框图。npm run blender:export 会重新质检，烘焙 2048 像素船体底色贴图，导出 GLB 并在空场景下重新导入。两项检查都使用独立进程，不改写主工程。

船体以米为单位，约 20.02 × 5.63 × 12.76 米。8 个网格、13 种材质、65,328 个三角面。质检时将船身还原至水平并使船底落在零平面，渲染时按吃水深度放置。海面为镜头范围内的开放曲面，独立于船模检查。

## 回放核验

在根目录运行 python3 blender/verify.py，需安装 FFmpeg 和 ffprobe。脚本校验编码、时长、分辨率、重复帧和三个区域的亮度变化，并在 _qa 中生成抽帧预览。镜头以十秒为一段，播放器会从头重播，首尾动作没有做无缝衔接。

| 原帖对照 | 观察结果 |
|---|---|
| 机位 | 低角度侧视，船头向右，船体完整保留 |
| 轮廓 | 近似原帖比例，船头和船尾的弧度有差异 |
| 结构 | 保留吊机、缆盘、护舷、栏杆和桅杆，舱顶设备较简化 |
| 材质 | 浅色船漆、深色下舷与金属栏杆，旧化程度较轻 |
| 灯光 | 保留斜射灯束和两处暖色反光，船身下部补光更集中 |
| 调色 | 蓝灰雾天、深色水面，近处反光延伸得更远 |

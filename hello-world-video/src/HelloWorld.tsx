import { useCurrentFrame, useVideoConfig, interpolate, Easing } from "remotion";

export const HelloWorld: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // 动画持续 2 秒（60 帧），从第 0 帧开始
  const animationDuration = 2 * fps; // 60 frames

  // 水平位移：从左边屏幕外飞到中间
  const translateX = interpolate(frame, [0, animationDuration], [-900, 0], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.out(Easing.back(1.5)), // 带一点回弹效果
  });

  // 旋转：从 -180 度旋转到 0 度
  const rotate = interpolate(frame, [0, animationDuration], [-180, 0], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  // 缩放：从 0.3 放大到 1
  const scale = interpolate(frame, [0, animationDuration], [0.3, 1], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
    easing: Easing.out(Easing.back(1.2)),
  });

  // 透明度：从 0 淡入到 1（前 0.5 秒）
  const opacity = interpolate(frame, [0, 0.5 * fps], [0, 1], {
    extrapolateRight: "clamp",
    extrapolateLeft: "clamp",
  });

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: "linear-gradient(135deg, #667eea 0%, #764ba2 50%, #f093fb 100%)",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        fontFamily: "Arial, sans-serif",
      }}
    >
      <div
        style={{
          fontSize: 120,
          fontWeight: "bold",
          color: "white",
          textShadow: "0 4px 20px rgba(0,0,0,0.3)",
          transform: `translateX(${translateX}px) rotate(${rotate}deg) scale(${scale})`,
          opacity,
        }}
      >
        Hello World
      </div>
    </div>
  );
};

import { useEffect, useRef } from "react";
import { useWorkspace } from "../lib/store";

export default function PS5Background() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const { theme } = useWorkspace();
  const resolvedThemeRef = useRef(theme.resolved);
  resolvedThemeRef.current = theme.resolved;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;

    let animationFrameId = 0;
    let width = 0;
    let height = 0;
    let time = 0;

    const prefersReducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;

    const handleResize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    window.addEventListener("resize", handleResize);
    handleResize();

    // 4 Ethereal PS5 Ribbon Streams
    const ribbons = [
      {
        baseY: 0.45,
        speed: 0.0008,
        amplitude: 75,
        wavelength: 0.002,
        phase: 0,
        thickness: 140,
        darkGradient: ["rgba(59, 130, 246, 0.16)", "rgba(147, 197, 253, 0.02)"],
        lightGradient: ["rgba(59, 130, 246, 0.07)", "rgba(219, 234, 254, 0.01)"],
        glow: "rgba(59, 130, 246, 0.3)",
      },
      {
        baseY: 0.58,
        speed: 0.0011,
        amplitude: 95,
        wavelength: 0.0016,
        phase: 1.8,
        thickness: 180,
        darkGradient: ["rgba(139, 92, 246, 0.15)", "rgba(196, 181, 253, 0.02)"],
        lightGradient: ["rgba(139, 92, 246, 0.06)", "rgba(237, 233, 254, 0.01)"],
        glow: "rgba(139, 92, 246, 0.28)",
      },
      {
        baseY: 0.38,
        speed: 0.0006,
        amplitude: 60,
        wavelength: 0.0025,
        phase: 3.4,
        thickness: 110,
        darkGradient: ["rgba(16, 185, 129, 0.13)", "rgba(167, 243, 208, 0.02)"],
        lightGradient: ["rgba(16, 185, 129, 0.05)", "rgba(209, 250, 229, 0.01)"],
        glow: "rgba(16, 185, 129, 0.22)",
      },
      {
        baseY: 0.68,
        speed: 0.0014,
        amplitude: 110,
        wavelength: 0.0013,
        phase: 4.9,
        thickness: 210,
        darkGradient: ["rgba(6, 182, 212, 0.12)", "rgba(165, 243, 252, 0.02)"],
        lightGradient: ["rgba(6, 182, 212, 0.05)", "rgba(207, 250, 254, 0.01)"],
        glow: "rgba(6, 182, 212, 0.25)",
      },
    ];

    const isDark = () =>
      resolvedThemeRef.current === "dark" ||
      document.documentElement.getAttribute("data-theme") === "dark";

    const render = () => {
      if (document.hidden) return;
      time += 1;
      ctx.clearRect(0, 0, width, height);

      const dark = isDark();

      // Draw each flowing ribbon
      ribbons.forEach((ribbon) => {
        const currentBaseY = height * ribbon.baseY;
        const currentThickness = ribbon.thickness;

        const grad = ctx.createLinearGradient(0, currentBaseY - 100, width, currentBaseY + 100);
        const colors = dark ? ribbon.darkGradient : ribbon.lightGradient;
        grad.addColorStop(0, colors[0]);
        grad.addColorStop(0.5, colors[0]);
        grad.addColorStop(1, colors[1]);

        ctx.save();
        ctx.fillStyle = grad;
        ctx.strokeStyle = dark ? "rgba(255, 255, 255, 0.04)" : "rgba(37, 99, 235, 0.03)";
        ctx.lineWidth = 1.5;

        ctx.beginPath();

        // Top curve
        ctx.moveTo(0, currentBaseY);
        for (let x = 0; x <= width; x += 30) {
          const y =
            currentBaseY +
            Math.sin(x * ribbon.wavelength + time * ribbon.speed + ribbon.phase) *
              ribbon.amplitude +
            Math.cos(x * 0.0009 - time * ribbon.speed * 0.6) * 30;
          ctx.lineTo(x, y);
        }

        // Bottom curve (to create the ribbon volume)
        for (let x = width; x >= 0; x -= 30) {
          const y =
            currentBaseY +
            currentThickness +
            Math.sin(
              x * ribbon.wavelength + time * ribbon.speed + ribbon.phase + 0.4,
            ) *
              (ribbon.amplitude * 0.85) +
            Math.cos(x * 0.0009 - time * ribbon.speed * 0.6 + 0.5) * 35;
          ctx.lineTo(x, y);
        }

        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      });

      if (!prefersReducedMotion) {
        animationFrameId = requestAnimationFrame(render);
      }
    };

    const handleVisibility = () => {
      if (!document.hidden && !prefersReducedMotion) {
        cancelAnimationFrame(animationFrameId);
        animationFrameId = requestAnimationFrame(render);
      }
    };

    document.addEventListener("visibilitychange", handleVisibility);
    render();

    return () => {
      window.removeEventListener("resize", handleResize);
      document.removeEventListener("visibilitychange", handleVisibility);
      cancelAnimationFrame(animationFrameId);
    };
  }, []);

  return (
    <div className="ps5-canvas-container" aria-hidden="true">
      <canvas ref={canvasRef} className="ps5-ribbons-canvas" />
    </div>
  );
}

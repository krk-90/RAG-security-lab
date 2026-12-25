import { useEffect, useRef } from "react";
import * as THREE from "three";

type Orb = {
  group: THREE.Group;
  desktop: THREE.Vector3;
  mobile: THREE.Vector3;
  desktopScale: number;
  mobileScale: number;
};

const desktopLayout = [
  [-0.72, 1.76, 0, 0.46],
  [0.7, 1.76, 0.1, 0.47],
  [-2.02, 0.57, -0.1, 0.57],
  [2.02, 0.57, 0.06, 0.57],
  [-2.0, -0.86, 0.1, 0.56],
  [2.0, -0.86, -0.08, 0.56],
  [-0.72, -1.92, -0.05, 0.48],
  [0.7, -1.92, 0.06, 0.48],
];

const mobileLayout = [
  [-0.92, 1.77, 0, 0.38],
  [0.92, 1.77, 0.1, 0.4],
  [-0.94, -1.78, 0.1, 0.4],
  [0.94, -1.78, -0.08, 0.38],
];

const palettes = [
  ["#1a2444", "#9b79c1", "#e1b888"],
  ["#e9d9c8", "#c59087", "#f6ebc8"],
  ["#343936", "#b8a890", "#8f9691"],
  ["#eee8dd", "#aaa398", "#d8c6b1"],
  ["#47584e", "#c8d0c2", "#839b80"],
  ["#826a50", "#d0b07d", "#eee3cd"],
  ["#313337", "#d0d0cb", "#777a78"],
  ["#d4d3cc", "#575d5a", "#c8b7a4"],
];

function makePatternTexture(index: number) {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 256;
  const context = canvas.getContext("2d");
  if (!context) return new THREE.CanvasTexture(canvas);

  const [base, light, accent] = palettes[index % palettes.length];
  const wash = context.createLinearGradient(0, 0, 512, 256);
  wash.addColorStop(0, base);
  wash.addColorStop(0.52, light);
  wash.addColorStop(1, accent);
  context.fillStyle = wash;
  context.fillRect(0, 0, 512, 256);

  const glow = context.createRadialGradient(150, 80, 12, 250, 140, 260);
  glow.addColorStop(0, "rgba(255,255,255,.62)");
  glow.addColorStop(1, "rgba(255,255,255,0)");
  context.fillStyle = glow;
  context.fillRect(0, 0, 512, 256);

  context.save();
  context.globalAlpha = 0.42;
  context.lineWidth = 1.2;
  for (let row = 0; row < 12; row += 1) {
    context.beginPath();
    const y = 22 + row * 21;
    for (let x = -24; x <= 536; x += 8) {
      const wave = Math.sin(x * 0.018 + row * 0.72 + index) * 13;
      const pointY = y + wave + Math.cos(x * 0.008 + row) * 8;
      if (x === -24) context.moveTo(x, pointY);
      else context.lineTo(x, pointY);
    }
    context.strokeStyle = row % 3 === 0 ? "#ffffff" : base;
    context.stroke();
  }
  context.restore();

  if (index % 2 === 0) {
    context.save();
    context.globalAlpha = 0.5;
    for (let stripe = 0; stripe < 8; stripe += 1) {
      context.strokeStyle = stripe % 2 ? "#ffffff" : accent;
      context.lineWidth = stripe % 3 === 0 ? 3 : 1;
      context.beginPath();
      context.moveTo(50 + stripe * 64, 0);
      context.lineTo(245 + stripe * 38, 256);
      context.stroke();
    }
    context.restore();
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

function makeEnvironment() {
  const canvas = document.createElement("canvas");
  canvas.width = 1024;
  canvas.height = 512;
  const context = canvas.getContext("2d");
  if (!context) return null;

  const room = context.createLinearGradient(0, 0, 0, 512);
  room.addColorStop(0, "#c7c5c0");
  room.addColorStop(0.53, "#f8f6f0");
  room.addColorStop(0.64, "#b8b5ad");
  room.addColorStop(1, "#89877f");
  context.fillStyle = room;
  context.fillRect(0, 0, 1024, 512);
  context.fillStyle = "rgba(69,67,61,.12)";
  context.fillRect(0, 322, 1024, 5);
  const windows = [
    { x: 104, y: 46, w: 126, h: 202 },
    { x: 380, y: 12, w: 154, h: 176 },
    { x: 744, y: 38, w: 111, h: 218 },
    { x: 914, y: 8, w: 68, h: 144 },
  ];
  windows.forEach(({ x, y, w, h }, index) => {
    context.save();
    context.filter = "blur(18px)";
    const glow = context.createLinearGradient(x, y, x + w, y + h);
    glow.addColorStop(0, "rgba(255,255,255,.86)");
    glow.addColorStop(1, index % 2 ? "rgba(249,239,215,.35)" : "rgba(255,255,255,.42)");
    context.fillStyle = glow;
    context.fillRect(x - 14, y - 12, w + 28, h + 25);
    context.restore();
    const pane = context.createLinearGradient(x, y, x + w, y + h);
    pane.addColorStop(0, "rgba(255,255,255,.96)");
    pane.addColorStop(.72, "rgba(252,250,244,.85)");
    pane.addColorStop(1, "rgba(231,227,216,.66)");
    context.fillStyle = pane;
    context.fillRect(x, y, w, h);
    context.fillStyle = "rgba(126,123,115,.5)";
    context.fillRect(x + w * .48, y, Math.max(2, w * .025), h);
    context.fillRect(x, y + h * .58, w, Math.max(2, h * .018));
  });
  context.fillStyle = "rgba(90,86,78,.1)";
  context.fillRect(0, 288, 1024, 21);
  const texture = new THREE.CanvasTexture(canvas);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export default function GlassScene() {
  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: true,
        powerPreference: "low-power",
      });
    } catch {
      host.dataset.webgl = "unavailable";
      return;
    }

    host.dataset.webgl = "ready";
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.35));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.14;
    renderer.domElement.setAttribute("aria-hidden", "true");
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.OrthographicCamera(-3, 3, 3.1, -3.1, 0.1, 40);
    camera.position.set(0, 0, 12);

    const environment = makeEnvironment();
    if (environment) scene.environment = environment;
    scene.add(new THREE.HemisphereLight(0xffffff, 0x716b62, 1.15));
    const keyLight = new THREE.DirectionalLight(0xffffff, 2.8);
    keyLight.position.set(-3.5, 5, 7);
    scene.add(keyLight);
    const warmLight = new THREE.PointLight(0xe9d4b4, 32, 12, 2);
    warmLight.position.set(4, -1.4, 3.4);
    scene.add(warmLight);

    const orbs: Orb[] = [];
    const total = Math.max(desktopLayout.length, mobileLayout.length);
    for (let index = 0; index < total; index += 1) {
      const group = new THREE.Group();
      const desktop = desktopLayout[index];
      const mobile = mobileLayout[index % mobileLayout.length];
      const radius = desktop[3];

      const inner = new THREE.Mesh(
        new THREE.SphereGeometry(radius * 0.91, 56, 40),
        new THREE.MeshStandardMaterial({
          map: makePatternTexture(index),
          roughness: 0.32,
          metalness: 0.08,
        }),
      );
      group.add(inner);

      const shellMaterial = new THREE.MeshPhysicalMaterial({
        color: 0xffffff,
        metalness: 0,
        roughness: 0.025,
        transmission: 1,
        thickness: radius * 1.55,
        ior: 1.52,
        clearcoat: 1,
        clearcoatRoughness: 0.08,
        envMapIntensity: 1.8,
      });
      group.add(new THREE.Mesh(new THREE.SphereGeometry(radius, 64, 48), shellMaterial));

      const rim = new THREE.Mesh(
        new THREE.SphereGeometry(radius * 1.005, 64, 48),
        new THREE.MeshBasicMaterial({
          color: index % 2 ? 0xe8d9c1 : 0xd9e0e0,
          transparent: true,
          opacity: 0.17,
          side: THREE.BackSide,
        }),
      );
      group.add(rim);
      scene.add(group);

      orbs.push({
        group,
        desktop: new THREE.Vector3(desktop[0], desktop[1], desktop[2]),
        mobile: new THREE.Vector3(mobile[0], mobile[1], mobile[2]),
        desktopScale: 1,
        mobileScale: 0.88,
      });
    }

    const pointer = new THREE.Vector2(0, 0);
    const pointerTarget = new THREE.Vector2(0, 0);
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;
    let active = true;
    let disposed = false;
    let mobile = false;
    const clock = new THREE.Clock();

    const resize = () => {
      const width = Math.max(host.clientWidth, 1);
      const height = Math.max(host.clientHeight, 1);
      const aspect = width / height;
      mobile = aspect < 0.82;
      const viewHeight = mobile ? 6.25 : 6.3;
      camera.left = (-viewHeight * aspect) / 2;
      camera.right = (viewHeight * aspect) / 2;
      camera.top = viewHeight / 2;
      camera.bottom = -viewHeight / 2;
      camera.updateProjectionMatrix();
      renderer.setSize(width, height, false);
      orbs.forEach((orb, index) => {
        orb.group.position.copy(mobile ? orb.mobile : orb.desktop);
        orb.group.scale.setScalar(mobile ? orb.mobileScale : orb.desktopScale);
        orb.group.visible = !mobile || index < mobileLayout.length;
      });
      render();
    };

    const render = () => {
      if (!disposed) renderer.render(scene, camera);
    };

    const animate = () => {
      if (disposed || reducedMotion.matches) return;
      frame = window.requestAnimationFrame(animate);
      if (!active) return;
      const time = clock.getElapsedTime();
      pointer.lerp(pointerTarget, 0.045);
      orbs.forEach((orb, index) => {
        orb.group.rotation.y = time * (index % 2 ? -0.055 : 0.045) + pointer.x * 0.055;
        orb.group.rotation.x = Math.sin(time * 0.42 + index) * 0.055 + pointer.y * 0.045;
        orb.group.position.y = (mobile ? orb.mobile.y : orb.desktop.y) + Math.sin(time * 0.42 + index * 0.75) * 0.028;
      });
      keyLight.position.x = -3.5 + pointer.x * 1.2;
      keyLight.position.y = 5 + pointer.y * 0.7;
      render();
    };

    const onPointerMove = (event: PointerEvent) => {
      const bounds = host.getBoundingClientRect();
      pointerTarget.set(
        ((event.clientX - bounds.left) / bounds.width - 0.5) * 2,
        -((event.clientY - bounds.top) / bounds.height - 0.5) * 2,
      );
    };
    const onPointerLeave = () => pointerTarget.set(0, 0);
    const onVisibilityChange = () => {
      active = document.visibilityState === "visible";
    };

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(host);
    const visibilityObserver = new IntersectionObserver(([entry]) => {
      active = entry.isIntersecting && document.visibilityState === "visible";
    });
    visibilityObserver.observe(host);
    host.addEventListener("pointermove", onPointerMove, { passive: true });
    host.addEventListener("pointerleave", onPointerLeave, { passive: true });
    document.addEventListener("visibilitychange", onVisibilityChange);
    resize();
    if (!reducedMotion.matches) animate();

    return () => {
      disposed = true;
      window.cancelAnimationFrame(frame);
      resizeObserver.disconnect();
      visibilityObserver.disconnect();
      host.removeEventListener("pointermove", onPointerMove);
      host.removeEventListener("pointerleave", onPointerLeave);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      scene.traverse((object) => {
        if (object instanceof THREE.Mesh) {
          object.geometry.dispose();
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          materials.forEach((material) => {
            if ("map" in material && material.map instanceof THREE.Texture) material.map.dispose();
            material.dispose();
          });
        }
      });
      environment?.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  return <div className="glass-scene" ref={hostRef} aria-hidden="true" />;
}

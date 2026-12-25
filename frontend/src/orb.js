import * as THREE from "../node_modules/three/build/three.module.js";

export function createOrb(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(132, 132, false);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
  camera.position.z = 4.2;

  // Ice-cyan particle sphere
  const count = 420;
  const positions = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const phi = Math.acos(1 - (2 * (i + 0.5)) / count);
    const theta = Math.PI * (1 + Math.sqrt(5)) * i;
    const r = 1.0 + (Math.random() - 0.5) * 0.08;
    positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    positions[i * 3 + 2] = r * Math.cos(phi);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  const mat = new THREE.PointsMaterial({
    color: 0x7ce8ff,
    size: 0.048,
    transparent: true,
    opacity: 0.85,
  });
  const particles = new THREE.Points(geo, mat);
  scene.add(particles);

  // Two thin rings for depth & parallax
  const ringMat = new THREE.MeshBasicMaterial({
    color: 0x7ce8ff,
    transparent: true,
    opacity: 0.35,
    side: THREE.DoubleSide,
  });
  const ring1 = new THREE.Mesh(new THREE.RingGeometry(1.28, 1.31, 64), ringMat);
  const ring2 = new THREE.Mesh(new THREE.RingGeometry(1.42, 1.44, 64), ringMat.clone());
  ring2.rotation.x = Math.PI / 2.4;
  scene.add(ring1, ring2);

  let state = "IDLE";
  let targetX = 0, targetY = 0;

  window.addEventListener("mousemove", (e) => {
    targetX = (e.clientX / window.innerWidth - 0.5) * 0.4;
    targetY = (e.clientY / window.innerHeight - 0.5) * 0.4;
  });

  const clock = new THREE.Clock();
  function animate() {
    requestAnimationFrame(animate);
    const t = clock.getElapsedTime();

    const speed =
      state === "THINKING" ? 1.8 :
      state === "EXECUTING" ? 2.4 :
      state === "SPEAKING" ? 1.2 :
      state === "LISTENING" ? 0.9 : 0.32;

    const pulse =
      state === "SPEAKING" ? 1 + Math.sin(t * 14) * 0.1 :
      state === "LISTENING" ? 1 + Math.sin(t * 8) * 0.06 :
      state === "ERROR" ? 1 + Math.sin(t * 20) * 0.05 :
      1 + Math.sin(t * 2) * 0.025;

    particles.rotation.y += 0.004 * speed;
    particles.rotation.x += 0.0015 * speed;
    particles.scale.setScalar(pulse);

    ring1.rotation.z = t * 0.5 * speed;
    ring2.rotation.y = -t * 0.7 * speed;
    ring1.rotation.y += (targetX - ring1.rotation.y) * 0.05;
    ring1.rotation.x += (targetY - ring1.rotation.x) * 0.05;

    mat.color.setHex(state === "ERROR" ? 0xff7b8a : 0x7ce8ff);
    ringMat.color.setHex(state === "ERROR" ? 0xff7b8a : 0x7ce8ff);
    renderer.render(scene, camera);
  }
  animate();

  return {
    setState(next) {
      state = next || "IDLE";
    },
  };
}

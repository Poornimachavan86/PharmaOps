if (window.gsap && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    gsap.from(".stat-card, .panel", { y: 24, duration: 0.6, stagger: 0.07, ease: "power2.out", clearProps: "transform" });
}

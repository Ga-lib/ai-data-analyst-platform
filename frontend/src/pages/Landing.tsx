import { Link } from "react-router-dom";

const VIDEO_URL =
  "https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260314_131748_f2ca2a28-fed7-44c8-b9a9-bd9acdd5ec31.mp4";

const NAV_LINKS = ["Home", "Studio", "About", "Journal", "Reach Us"];

export default function Landing() {
  return (
    <div className="relative min-h-screen overflow-hidden">
      <video
        className="absolute inset-0 z-0 h-full w-full object-cover"
        src={VIDEO_URL}
        autoPlay
        loop
        muted
        playsInline
      />

      <div className="relative z-10 flex min-h-screen flex-col">
        <nav className="flex items-center justify-between px-8 py-6">
          <div className="font-display text-3xl tracking-tight">
            Velorah<sup className="text-xs">®</sup>
          </div>

          <ul className="hidden items-center gap-8 md:flex">
            {NAV_LINKS.map((link, i) => (
              <li key={link}>
                <a
                  href="#"
                  className={`text-sm transition-colors hover:text-foreground ${i === 0 ? "text-foreground" : "text-muted-foreground"}`}
                >
                  {link}
                </a>
              </li>
            ))}
          </ul>

          <Link to="/login" className="liquid-glass rounded-full px-6 py-2.5 text-sm text-foreground transition hover:scale-[1.03]">
            Begin Journey
          </Link>
        </nav>

        <main className="flex flex-1 flex-col items-center justify-center px-6 pb-40 pt-32 text-center">
          <h1 className="animate-fade-rise max-w-7xl font-display text-5xl font-normal leading-[0.95] tracking-[-2.46px] sm:text-7xl md:text-8xl">
            Where <em className="not-italic text-muted-foreground">dreams</em> rise{" "}
            <em className="not-italic text-muted-foreground">through the silence.</em>
          </h1>

          <p className="animate-fade-rise-delay mt-8 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg">
            Drop in a spreadsheet and let a team of AI agents clean it, explore it, and tell you what it means. Ask your
            data anything, in plain words.
          </p>

          <Link
            to="/register"
            className="liquid-glass animate-fade-rise-delay-2 mt-12 cursor-pointer rounded-full px-14 py-5 text-base text-foreground transition hover:scale-[1.03]"
          >
            Begin Journey
          </Link>
        </main>
      </div>
    </div>
  );
}

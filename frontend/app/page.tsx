import { ArrowDown, ArrowUpRight, BookOpen, FileText, Layers3, ScanText, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { SystemStatus } from "@/components/common/system-status";

const capabilities = [
  { icon: Layers3, number: "01", title: "Bring your context.", text: "Independent knowledge bases will keep your research, policies, and project documents organized." },
  { icon: ScanText, number: "02", title: "Find the connection.", text: "A retrieval pipeline will surface relevant passages before a model constructs an answer." },
  { icon: ShieldCheck, number: "03", title: "Go back to the source.", text: "Validated citations and private, scoped retrieval are central to the architecture." },
];

export default function Home() {
  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      <header className="site-header">
        <Link href="/" className="brand" aria-label="Knowbase AI home">
          <span className="brand-mark"><BookOpen size={21} strokeWidth={1.7} /></span>
          knowbase<span className="brand-ai">AI</span>
        </Link>
        <span className="preview-label"><span />Development preview</span>
        <a className="header-link" href="#system">System status <ArrowUpRight size={15} /></a>
      </header>
      <main id="main">
        <section className="hero">
          <div className="hero-copy">
            <span className="eyebrow"><span className="short-rule" /> A CLEARER WAY TO WORK WITH KNOWLEDGE</span>
            <h1>Your knowledge.<br />Connected by<br /><em>intelligence.</em></h1>
            <p className="hero-description">The answer is somewhere in your documents.<br className="desktop-break" /> We’re building a workspace to help you find it—and understand where it came from.</p>
            <div className="hero-actions">
              <Button asChild><a href="#system">Explore the foundation <ArrowDown size={16} /></a></Button>
              <span className="hero-note">Built for depth. Grounded in sources.</span>
            </div>
          </div>
          <div className="knowledge-art" aria-label="Illustration of documents connected to a source-grounded knowledge base" role="img">
            <div className="art-grid" />
            <div className="orbit orbit-one" /><div className="orbit orbit-two" />
            <div className="source-paper paper-one"><FileText size={20} /><span>Research notes</span><i /><i /><i /></div>
            <div className="source-paper paper-two"><FileText size={20} /><span>Project handbook</span><i /><i /><i /></div>
            <div className="knowledge-core"><BookOpen size={40} strokeWidth={1.2} /><span>Your knowledge,<br />connected.</span></div>
            <span className="art-label">CONTEXT BECOMES CLARITY</span>
            <span className="art-index">KB / 001</span>
          </div>
        </section>
        <section className="principles" aria-label="Product direction">
          {capabilities.map(({ icon: Icon, number, title, text }) => (
            <article className="principle" key={number}>
              <div className="principle-top"><Icon size={23} strokeWidth={1.5} /><span>{number}</span></div>
              <h2>{title}</h2><p>{text}</p>
            </article>
          ))}
        </section>
        <div id="system"><SystemStatus /></div>
        <p className="development-note">This is the initial application shell. Authentication, document uploads, and chat are being built in the phases documented in DEVELOPMENT_PLAN.md.</p>
      </main>
      <footer className="site-footer"><span>Knowbase AI</span><span>Your knowledge. Connected by intelligence.</span><span>Foundation / v0.1</span></footer>
    </>
  );
}

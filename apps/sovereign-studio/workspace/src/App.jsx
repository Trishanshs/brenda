import { BrowserRouter, Routes, Route, useLocation } from 'react-router-dom';
import Home from './pages/Home';
import Editor from './pages/Editor';
import BottomCommandBar from './components/BottomCommandBar';
import { CanvasProvider } from './store/CanvasContext';
import AboutUs from "./pages/AboutUs";
import Services from "./pages/Services";
import Work from "./pages/Work";
import Portfolio from "./pages/Portfolio";
import Blog from "./pages/Blog";
import Contact from "./pages/Contact";
import FAQ from "./pages/FAQ";
import Testimonials from "./pages/Testimonials";
import HeroSection from "./pages/HeroSection";
import FeatureGridBentoBox from "./pages/FeatureGridBentoBox";
import MetricsShowcaseTimeline from "./pages/MetricsShowcaseTimeline";
import TestimonialsSocialProof from "./pages/TestimonialsSocialProof";
import InteractiveFAQAccordions from "./pages/InteractiveFAQAccordions";
import CTABannerFooter from "./pages/CTABannerFooter";
import About from "./pages/About";
function AppContent() {
  const location = useLocation();
  const isEditor = location.pathname === '/editor';
  return <div className="relative min-h-screen flex flex-col">
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/editor" element={<Editor />} />
      
          <Route path="/about" element={<AboutUs />} />
        
          <Route path="/services" element={<Services />} />
        
          <Route path="/work" element={<Work />} />
        
          <Route path="/portfolio" element={<Portfolio />} />
        
          <Route path="/blog" element={<Blog />} />
        
          <Route path="/contact" element={<Contact />} />
        
          <Route path="/faq" element={<FAQ />} />
        
          <Route path="/testimonials" element={<Testimonials />} />
        
          <Route path="/hero" element={<HeroSection />} />
        
          <Route path="/features" element={<FeatureGridBentoBox />} />
        
          <Route path="/metrics" element={<MetricsShowcaseTimeline />} />
        
          <Route path="/testimonials" element={<TestimonialsSocialProof />} />
        
          <Route path="/faq" element={<InteractiveFAQAccordions />} />
        
          <Route path="/cta" element={<CTABannerFooter />} />
        
          <Route path="/about" element={<About />} />
        </Routes>
      {isEditor && <BottomCommandBar />}
    </div>;
}
export default function App() {
  return <CanvasProvider>
      <BrowserRouter>
        <AppContent />
      </BrowserRouter>
    </CanvasProvider>;
}
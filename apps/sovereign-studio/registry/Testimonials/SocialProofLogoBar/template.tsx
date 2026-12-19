<div aria-label="SocialProofLogoBar" className="w-full py-12 bg-white dark:bg-gray-950 border-y border-gray-100 dark:border-gray-900">
  <div className="max-w-7xl mx-auto px-6">
    <p className="text-center text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-widest mb-8">Trusted by the world's most innovative teams</p>
    <div className="flex flex-wrap justify-center items-center gap-8 md:gap-16 opacity-50 grayscale hover:grayscale-0 transition-all duration-500">
      {[1,2,3,4,5].map(i => (
        <div key={i} className="h-8 flex items-center justify-center font-black text-xl text-gray-900 dark:text-white">
          LOGO {i}
        </div>
      ))}
    </div>
  </div>
</div>
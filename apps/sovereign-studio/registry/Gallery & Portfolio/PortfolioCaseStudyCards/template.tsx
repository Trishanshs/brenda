<div aria-label="PortfolioCaseStudyCards" className="w-full py-24 bg-white dark:bg-gray-950">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="grid grid-cols-2 max-md:grid-cols-1 gap-12">
      {[1,2,3,4].map(i => (
        <div key={i} className="group cursor-pointer">
          <div className="w-full aspect-video bg-gray-100 dark:bg-gray-800 rounded-2xl mb-6 overflow-hidden relative">
            <div className="absolute inset-0 bg-indigo-600/10 opacity-0 group-hover:opacity-100 transition-opacity"></div>
          </div>
          <div className="flex items-center gap-3 text-sm font-semibold text-indigo-600 dark:text-indigo-400 mb-2">
            <span>Case Study</span> &bull; <span>Branding</span>
          </div>
          <h3 className="text-2xl font-bold text-gray-900 dark:text-white mb-2 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors">Reimagining the future of finance</h3>
          <p className="text-gray-600 dark:text-gray-400">How we helped FinTech Corp increase their conversion rate by 300% in just two months.</p>
        </div>
      ))}
    </div>
  </div>
</div>
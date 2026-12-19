<div aria-label="PortfolioFeaturedGrid" className="w-full py-24 bg-white dark:bg-black">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="grid grid-cols-3 max-lg:grid-cols-1 gap-8">
      <div className="lg:col-span-2 group cursor-pointer">
        <div className="w-full h-full min-h-[400px] bg-gray-100 dark:bg-gray-900 rounded-3xl overflow-hidden relative flex flex-col justify-end p-8 border border-gray-200 dark:border-gray-800">
          <div className="absolute inset-0 bg-gradient-to-t from-black/80 to-transparent z-10"></div>
          <div className="relative z-20">
            <span className="bg-white text-black text-xs font-bold uppercase px-3 py-1 rounded-full mb-4 inline-block">Featured</span>
            <h2 className="text-3xl font-bold text-white mb-2 group-hover:underline">The Apex Project</h2>
            <p className="text-gray-300">A complete digital transformation for the enterprise.</p>
          </div>
        </div>
      </div>
      <div className="lg:col-span-1 flex flex-col gap-8">
        {[1,2].map(i => (
          <div key={i} className="w-full flex-1 bg-gray-100 dark:bg-gray-900 rounded-3xl overflow-hidden relative flex flex-col justify-end p-6 border border-gray-200 dark:border-gray-800 group cursor-pointer">
            <div className="absolute inset-0 bg-gradient-to-t from-black/80 to-transparent z-10"></div>
            <div className="relative z-20">
              <h3 className="text-xl font-bold text-white group-hover:underline">Sub Project {i}</h3>
            </div>
          </div>
        ))}
      </div>
    </div>
  </div>
</div>
<div aria-label="PortfolioThreeColumn" className="w-full py-24 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-7xl mx-auto px-6 lg:px-8 text-center">
    <h2 className="text-4xl font-bold text-gray-900 dark:text-white mb-16">Latest Projects</h2>
    <div className="grid grid-cols-3 max-md:grid-cols-1 gap-8 text-left">
      {[1,2,3].map(i => (
        <div key={i} className="bg-white dark:bg-gray-800 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-700 overflow-hidden hover:shadow-xl transition-shadow duration-300">
          <div className="w-full h-48 bg-gray-200 dark:bg-gray-700"></div>
          <div className="p-6">
            <div className="text-xs font-bold uppercase tracking-wider text-gray-500 dark:text-gray-400 mb-2">Development</div>
            <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">Project Name {i}</h3>
            <p className="text-gray-600 dark:text-gray-400 text-sm mb-4">A brief description of the project and the impact it had.</p>
            <a href="#" className="text-indigo-600 dark:text-indigo-400 font-medium text-sm hover:underline">Read full story &rarr;</a>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>
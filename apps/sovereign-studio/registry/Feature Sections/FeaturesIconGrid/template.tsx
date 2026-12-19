<div aria-label="FeaturesIconGrid" className="w-full py-24 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="text-center mb-16">
      <h2 className="text-3xl font-bold text-gray-900 dark:text-white sm:text-4xl">Everything you need to scale</h2>
      <p className="mt-4 text-lg text-gray-600 dark:text-gray-400">A comprehensive suite of tools built for modern teams.</p>
    </div>
    <div className="grid grid-cols-3 max-lg:grid-cols-2 max-md:grid-cols-1 gap-8">
      {[1,2,3,4,5,6].map((i) => (
        <div key={i} className="bg-white dark:bg-gray-800 p-8 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-700 hover:shadow-md transition-shadow">
          <div className="w-12 h-12 bg-blue-100 dark:bg-blue-900/30 rounded-xl flex items-center justify-center text-blue-600 dark:text-blue-400 mb-6">
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.5" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
          </div>
          <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">Feature {i}</h3>
          <p className="text-gray-600 dark:text-gray-400">Brief description of this amazing feature and how it helps the user achieve their goals faster.</p>
        </div>
      ))}
    </div>
  </div>
</div>
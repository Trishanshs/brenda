<div aria-label="FeaturesNumberedSteps" className="w-full py-24 bg-white dark:bg-black text-center">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-16">How it works</h2>
    <div className="grid grid-cols-4 max-md:grid-cols-1 gap-8">
      {['Connect Account', 'Import Data', 'Configure Rules', 'Go Live'].map((step, i) => (
        <div key={i} className="relative flex flex-col items-center">
          <div className="w-16 h-16 rounded-full bg-gray-900 dark:bg-white text-white dark:text-gray-900 flex items-center justify-center text-2xl font-bold mb-6 z-10">
            {i + 1}
          </div>
          {i !== 3 && <div className="block max-md:hidden absolute top-8 left-[50%] w-full h-[2px] bg-gray-200 dark:bg-gray-800 -z-0"></div>}
          <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">{step}</h3>
          <p className="text-gray-600 dark:text-gray-400 text-sm">Brief explanation of this step in the process.</p>
        </div>
      ))}
    </div>
  </div>
</div>
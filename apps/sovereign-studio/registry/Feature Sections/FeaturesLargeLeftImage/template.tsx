<div aria-label="FeaturesLargeLeftImage" className="w-full py-24 bg-white dark:bg-black">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="lg:grid lg:grid-cols-2 lg:gap-16 items-center">
      <div className="mb-12 lg:mb-0">
        <div className="w-full rounded-2xl overflow-hidden aspect-[4/5] bg-gray-100 dark:bg-gray-800 flex items-center justify-center">
          <span className="text-gray-400">Large Vertical Product Image</span>
        </div>
      </div>
      <div>
        <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-8">Designed for professionals</h2>
        <div className="space-y-10">
          {[
            { title: 'Advanced Analytics', desc: 'Get deep insights into your user behavior with our custom reporting engine.' },
            { title: 'Custom Workflows', desc: 'Build logic that matches your exact business needs without compromise.' },
            { title: 'Role-based Access', desc: 'Control exactly who sees what with granular permissions and audit logs.' }
          ].map((feat, i) => (
            <div key={i} className="flex">
              <div className="flex-shrink-0 mt-1">
                <div className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 dark:bg-blue-900/50 text-blue-600 dark:text-blue-400 font-bold">{i+1}</div>
              </div>
              <div className="ml-4">
                <h3 className="text-xl font-bold text-gray-900 dark:text-white">{feat.title}</h3>
                <p className="mt-2 text-gray-600 dark:text-gray-400">{feat.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  </div>
</div>
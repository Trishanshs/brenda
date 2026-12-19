<div aria-label="AboutTimeline" className="w-full py-24 bg-gray-50 dark:bg-black">
  <div className="max-w-3xl mx-auto px-6 lg:px-8 text-center">
    <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-16">Our Journey</h2>
    <div className="space-y-12 relative before:absolute before:inset-0 before:ml-5 before:-translate-x-px md:before:mx-auto md:before:translate-x-0 before:h-full before:w-0.5 before:bg-gradient-to-b before:from-transparent before:via-gray-300 dark:before:via-gray-700 before:to-transparent">
      {[
        { year: '2022', title: 'The Idea', desc: 'Started in a small garage in San Francisco with a vision.' },
        { year: '2023', title: 'Seed Funding', desc: 'Raised $2M to build out the core engineering team.' },
        { year: '2024', title: 'Beta Launch', desc: 'Opened the platform to our first 1,000 early adopters.' },
        { year: '2026', title: 'Global Expansion', desc: 'Now serving over 100,000 customers worldwide.' }
      ].map((item, i) => (
        <div key={i} className="relative flex items-center justify-between md:justify-normal md:odd:flex-row-reverse group is-active">
          <div className="flex items-center justify-center w-10 h-10 rounded-full border-4 border-white dark:border-black bg-indigo-600 text-white font-bold shrink-0 md:order-1 md:group-odd:-translate-x-1/2 md:group-even:translate-x-1/2 shadow"></div>
          <div className="w-[calc(100%-4rem)] md:w-[calc(50%-2.5rem)] bg-white dark:bg-gray-900 p-6 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 text-left">
            <span className="text-indigo-600 dark:text-indigo-400 font-bold mb-1 block">{item.year}</span>
            <h3 className="text-xl font-bold text-gray-900 dark:text-white mb-2">{item.title}</h3>
            <p className="text-gray-600 dark:text-gray-400">{item.desc}</p>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>
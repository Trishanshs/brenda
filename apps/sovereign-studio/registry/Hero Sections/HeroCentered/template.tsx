<div aria-label="HeroCentered" className="relative w-full min-h-[80vh] flex items-center justify-center bg-white dark:bg-gray-950 overflow-hidden">
  <div className="absolute inset-0 z-0">
    <div className="absolute top-0 inset-x-0 h-40 bg-gradient-to-b from-gray-100 dark:from-gray-900 to-transparent"></div>
    <div className="absolute bottom-0 inset-x-0 h-40 bg-gradient-to-t from-gray-100 dark:from-gray-900 to-transparent"></div>
    <svg className="absolute inset-0 h-full w-full stroke-gray-200 dark:stroke-gray-800 [mask-image:radial-gradient(100%_100%_at_top_center,white,transparent)]" aria-hidden="true">
      <defs>
        <pattern id="grid-pattern" width="40" height="40" patternUnits="userSpaceOnUse">
          <path d="M.5 40V.5H40" fill="none" strokeDasharray="4 4" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" strokeWidth="0" fill="url(#grid-pattern)" />
    </svg>
  </div>
  
  <div className="relative z-10 max-w-5xl mx-auto px-6 lg:px-8 text-center flex flex-col items-center">
    <div className="inline-flex items-center rounded-full px-3 py-1 text-sm font-semibold text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-900/30 ring-1 ring-inset ring-blue-500/20 mb-8 backdrop-blur-sm">
      <span className="flex h-2 w-2 rounded-full bg-blue-600 mr-2 animate-pulse"></span>
      Announcing our next generation platform
    </div>
    <h1 className="text-7xl max-md:text-5xl font-extrabold tracking-tight text-gray-900 dark:text-white leading-[1.1] mb-6">
      Build software <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-600 to-indigo-600">faster than ever</span>.
    </h1>
    <p className="mt-6 text-xl leading-8 text-gray-600 dark:text-gray-300 max-w-3xl mb-10">
      Stop fighting with complex configurations and boilerplate. Our platform gives you the tools you need to ship products at lightspeed, focusing on what actually matters.
    </p>
    <div className="flex flex-row max-md:flex-col items-center justify-center gap-4 w-full">
      <button className="w-full sm:w-auto px-8 py-4 bg-gray-900 dark:bg-white text-white dark:text-gray-900 font-bold rounded-xl shadow-lg hover:shadow-xl hover:scale-105 transition-all duration-300 flex items-center justify-center">
        Start building for free
        <svg className="ml-2 w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M14 5l7 7m0 0l-7 7m7-7H3"></path></svg>
      </button>
      <button className="w-full sm:w-auto px-8 py-4 bg-white dark:bg-gray-900 text-gray-900 dark:text-white font-bold rounded-xl shadow-sm border border-gray-200 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors flex items-center justify-center">
        Read the docs
      </button>
    </div>
    <div className="mt-14 flex items-center gap-x-6 text-sm text-gray-500 dark:text-gray-400">
      <div className="flex -space-x-2">
        {[1, 2, 3, 4, 5].map((i) => (
          <img key={i} className="inline-block h-8 w-8 rounded-full ring-2 ring-white dark:ring-gray-950 object-cover" src={`/resources/placeholder-images/avatar-${i}.jpg`} alt={`User ${i}`} />
        ))}
      </div>
      <p>Joined by 10,000+ developers</p>
    </div>
  </div>
</div>
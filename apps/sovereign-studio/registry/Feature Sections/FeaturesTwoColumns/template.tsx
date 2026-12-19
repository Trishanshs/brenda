<div aria-label="FeaturesTwoColumns" className="w-full py-24 bg-white dark:bg-gray-950">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="flex flex-row max-md:flex-col items-center gap-16 mb-24">
      <div className="w-1/2 max-md:w-full">
        <div className="bg-indigo-50 dark:bg-indigo-900/20 rounded-2xl aspect-square flex items-center justify-center">
          <span className="text-indigo-400 font-medium">Illustration 1</span>
        </div>
      </div>
      <div className="w-1/2 max-md:w-full">
        <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-4">Automate your workflow</h2>
        <p className="text-lg text-gray-600 dark:text-gray-300 mb-6">Create powerful automations without writing a single line of code. Connect your favorite apps and let the platform do the heavy lifting.</p>
        <ul className="space-y-3">
          {['Visual drag-and-drop builder', '500+ pre-built templates', 'Real-time execution logs'].map((item, i) => (
            <li key={i} className="flex items-center text-gray-700 dark:text-gray-300">
              <svg className="w-5 h-5 text-indigo-500 mr-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7"></path></svg>
              {item}
            </li>
          ))}
        </ul>
      </div>
    </div>

    <div className="flex flex-row max-md:flex-col-reverse items-center gap-16">
      <div className="w-1/2 max-md:w-full">
        <div className="bg-emerald-50 dark:bg-emerald-900/20 rounded-2xl aspect-square flex items-center justify-center">
          <span className="text-emerald-400 font-medium">Illustration 2</span>
        </div>
      </div>
      <div className="w-1/2 max-md:w-full">
        <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-4">Collaborate in real-time</h2>
        <p className="text-lg text-gray-600 dark:text-gray-300 mb-6">Invite your entire team to work together in the same workspace. Leave comments, assign tasks, and track progress effortlessly.</p>
        <button className="text-emerald-600 dark:text-emerald-400 font-semibold flex items-center hover:underline">
          Explore collaboration features <svg className="w-4 h-4 ml-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M9 5l7 7-7 7"></path></svg>
        </button>
      </div>
    </div>
  </div>
</div>
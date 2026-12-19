<div aria-label="ContactMultiStepForm" className="w-full py-24 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-2xl mx-auto px-6">
    <div className="bg-white dark:bg-gray-800 rounded-3xl p-10 shadow-xl border border-gray-100 dark:border-gray-700">
      <div className="flex justify-between items-center mb-8 border-b border-gray-100 dark:border-gray-700 pb-4">
        <h3 className="text-xl font-bold text-gray-900 dark:text-white">Request a Quote</h3>
        <span className="text-sm font-semibold text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-900/30 px-3 py-1 rounded-full">Step 1 of 3</span>
      </div>
      <form>
        <h4 className="text-lg font-medium text-gray-900 dark:text-white mb-4">What service are you interested in?</h4>
        <div className="space-y-3 mb-8">
          {['Web Development', 'Mobile App', 'UI/UX Design', 'Consulting'].map((opt, i) => (
            <label key={i} className="flex items-center p-4 border border-gray-200 dark:border-gray-700 rounded-xl cursor-pointer hover:bg-gray-50 dark:hover:bg-gray-750 transition-colors">
              <input type="radio" name="service" className="w-5 h-5 text-indigo-600 focus:ring-indigo-500" />
              <span className="ml-3 text-gray-900 dark:text-white font-medium">{opt}</span>
            </label>
          ))}
        </div>
        <div className="flex justify-end">
          <button type="button" className="px-8 py-3 bg-gray-900 dark:bg-white text-white dark:text-gray-900 font-bold rounded-xl hover:opacity-90">Continue &rarr;</button>
        </div>
      </form>
    </div>
  </div>
</div>
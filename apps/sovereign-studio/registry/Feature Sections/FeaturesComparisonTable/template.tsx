<div aria-label="FeaturesComparisonTable" className="w-full py-24 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-4xl mx-auto px-6">
    <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-12 text-center">Why choose us over the competition?</h2>
    <div className="bg-white dark:bg-gray-800 rounded-2xl shadow overflow-hidden">
      <table className="w-full text-left border-collapse">
        <thead>
          <tr>
            <th className="p-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900">Feature</th>
            <th className="p-4 border-b border-gray-200 dark:border-gray-700 bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 font-bold text-center">Our Platform</th>
            <th className="p-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900 text-gray-500 text-center">Others</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
          {['Unlimited Users', 'Custom Domains', '24/7 Phone Support', 'API Access', 'White-labeling'].map((feat, i) => (
            <tr key={i}>
              <td className="p-4 text-gray-900 dark:text-gray-100 font-medium">{feat}</td>
              <td className="p-4 text-center bg-indigo-50/50 dark:bg-indigo-900/10">
                <svg className="w-6 h-6 text-green-500 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7"></path></svg>
              </td>
              <td className="p-4 text-center text-gray-400">
                {i % 2 === 0 ? <svg className="w-6 h-6 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12"></path></svg> : <span className="text-sm border border-gray-200 dark:border-gray-600 rounded px-2 py-1">Add-on</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
</div>
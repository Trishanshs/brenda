<div aria-label="PricingFeatureTable" className="w-full py-24 bg-white dark:bg-gray-900">
  <div className="max-w-6xl mx-auto px-6">
    <h2 className="text-3xl font-bold text-center text-gray-900 dark:text-white mb-16">Compare Plans</h2>
    <div className="overflow-x-auto">
      <table className="w-full text-left border-collapse min-w-[600px]">
        <thead>
          <tr className="border-b-2 border-gray-200 dark:border-gray-700">
            <th className="py-4 px-6 w-1/3 text-lg font-semibold text-gray-900 dark:text-white">Features</th>
            <th className="py-4 px-6 text-center">
              <div className="text-xl font-bold text-gray-900 dark:text-white">Starter</div>
              <div className="text-lg text-gray-500 mt-1">$9/mo</div>
              <button className="mt-4 w-full py-2 bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-white rounded-lg font-medium text-sm hover:bg-gray-200 dark:hover:bg-gray-700">Choose Starter</button>
            </th>
            <th className="py-4 px-6 text-center border-l border-r border-indigo-200 dark:border-indigo-900/50 bg-indigo-50/50 dark:bg-indigo-900/10">
              <div className="text-xl font-bold text-indigo-600 dark:text-indigo-400">Pro</div>
              <div className="text-lg text-gray-500 mt-1">$29/mo</div>
              <button className="mt-4 w-full py-2 bg-indigo-600 text-white rounded-lg font-medium text-sm hover:bg-indigo-700 shadow-md">Choose Pro</button>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200 dark:divide-gray-800 text-gray-700 dark:text-gray-300">
          {['Max Users', 'Storage', 'Custom Domains', 'Analytics', 'Support'].map((feat, i) => (
            <tr key={i} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
              <td className="py-4 px-6 font-medium">{feat}</td>
              <td className="py-4 px-6 text-center">{i === 0 ? '1' : i === 1 ? '5GB' : i === 4 ? 'Email' : 'No'}</td>
              <td className="py-4 px-6 text-center border-l border-r border-indigo-100 dark:border-indigo-900/30 bg-indigo-50/30 dark:bg-indigo-900/5 font-semibold text-gray-900 dark:text-white">{i === 0 ? 'Unlimited' : i === 1 ? '100GB' : i === 4 ? '24/7 Priority' : 'Yes'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
</div>
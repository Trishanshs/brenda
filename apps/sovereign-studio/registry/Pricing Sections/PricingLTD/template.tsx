<div aria-label="PricingLTD" className="w-full py-24 px-6 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-4xl mx-auto">
    <div className="bg-white dark:bg-gray-800 rounded-3xl shadow-2xl overflow-hidden flex flex-row max-md:flex-col relative">
      <div className="absolute top-0 right-0 transform translate-x-4 -translate-y-4">
        <div className="bg-gradient-to-r from-pink-500 to-purple-600 text-white text-sm font-bold uppercase py-1 px-8 shadow-lg transform rotate-45 mt-8 mr-[-2rem]">
          LTD Offer
        </div>
      </div>
      <div className="p-10 md:p-16 flex-1 flex flex-col justify-center">
        <h3 className="text-sm font-semibold text-purple-600 dark:text-purple-400 uppercase tracking-wider mb-2">Lifetime Deal</h3>
        <h2 className="text-4xl font-extrabold text-gray-900 dark:text-white mb-4">Pay once, use forever.</h2>
        <p className="text-gray-600 dark:text-gray-300 text-lg mb-8">
          Get unlimited access to all features with a single, one-time payment. Stop paying monthly subscriptions and own your tools.
        </p>
        <div className="flex items-baseline mb-8">
          <span className="text-6xl font-extrabold text-gray-900 dark:text-white">$299</span>
          <span className="text-xl text-gray-500 ml-2 line-through">$1,200/yr</span>
        </div>
        <button className="w-full py-4 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 text-white font-bold text-lg shadow-lg hover:shadow-xl hover:from-purple-700 hover:to-indigo-700 transition-all transform hover:-translate-y-1">
          Claim Lifetime Access
        </button>
        <p className="text-center text-sm text-gray-500 mt-4 flex items-center justify-center">
          <svg className="w-4 h-4 mr-1 text-green-500" fill="currentColor" viewBox="0 0 20 20"><path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd"></path></svg>
          30-day money-back guarantee
        </p>
      </div>
      <div className="bg-gray-100 dark:bg-gray-850 p-10 md:p-16 flex-1 flex flex-col justify-center border-t md:border-t-0 md:border-l border-gray-200 dark:border-gray-700">
        <h4 className="text-xl font-bold text-gray-900 dark:text-white mb-6">What's included</h4>
        <ul className="space-y-4">
          {['Unlimited Projects', 'Custom Domains', 'White-label Branding', 'Priority Support', 'All Future Updates', 'API Access'].map((feature, i) => (
            <li key={i} className="flex items-center text-gray-700 dark:text-gray-300">
              <span className="w-8 h-8 rounded-full bg-purple-100 dark:bg-purple-900/30 flex items-center justify-center mr-4 text-purple-600 dark:text-purple-400">
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7"></path></svg>
              </span>
              <span className="font-medium">{feature}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  </div>
</div>
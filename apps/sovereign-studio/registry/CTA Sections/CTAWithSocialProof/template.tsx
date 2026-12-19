<div aria-label="CTAWithSocialProof" className="w-full py-24 bg-indigo-50 dark:bg-indigo-900/10">
  <div className="max-w-4xl mx-auto px-6 text-center">
    <h2 className="text-3xl font-bold text-gray-900 dark:text-white sm:text-4xl mb-8">Join thousands of creators</h2>
    <div className="flex justify-center -space-x-3 mb-8">
      {[1,2,3,4,5].map(i => (
        <img key={i} className="w-12 h-12 rounded-full border-4 border-indigo-50 dark:border-gray-900 object-cover" src={'/resources/placeholder-images/avatar-'+i+'.jpg'} alt="Avatar" />
      ))}
      <div className="w-12 h-12 rounded-full border-4 border-indigo-50 dark:border-gray-900 bg-gray-100 dark:bg-gray-800 flex items-center justify-center text-xs font-bold text-gray-600 dark:text-gray-300">
        +2k
      </div>
    </div>
    <button className="px-10 py-4 bg-indigo-600 text-white font-bold rounded-full shadow-xl hover:bg-indigo-700 hover:shadow-2xl transition-all transform hover:-translate-y-1">Create your free account</button>
  </div>
</div>
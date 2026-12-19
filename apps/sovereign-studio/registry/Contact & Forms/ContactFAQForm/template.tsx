<div aria-label="ContactFAQForm" className="w-full py-24 bg-white dark:bg-gray-950">
  <div className="max-w-7xl mx-auto px-6 lg:px-8 grid grid-cols-2 max-lg:grid-cols-1 gap-16">
    <div>
      <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-8">Frequently asked questions</h2>
      <div className="space-y-6">
        {[
          { q: "How long does implementation take?", a: "Most customers are fully onboarded and deployed within 2 weeks." },
          { q: "Do you offer custom integrations?", a: "Yes, our enterprise plan includes up to 3 custom integrations." },
          { q: "What happens to my data if I cancel?", a: "You can export all your data anytime. We securely delete it after 30 days." }
        ].map((faq, i) => (
          <div key={i} className="border-b border-gray-200 dark:border-gray-800 pb-6">
            <h4 className="text-lg font-bold text-gray-900 dark:text-white mb-2">{faq.q}</h4>
            <p className="text-gray-600 dark:text-gray-400">{faq.a}</p>
          </div>
        ))}
      </div>
    </div>
    <div className="bg-gray-50 dark:bg-gray-900 p-8 rounded-3xl border border-gray-100 dark:border-gray-800">
      <h3 className="text-2xl font-bold text-gray-900 dark:text-white mb-2">Still have questions?</h3>
      <p className="text-gray-600 dark:text-gray-400 mb-8">Send us a message and we'll get right back to you.</p>
      <form className="space-y-4">
        <input type="email" placeholder="Your Email" className="w-full px-4 py-3 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 focus:ring-2 focus:ring-indigo-500" />
        <textarea rows="4" placeholder="Your Message" className="w-full px-4 py-3 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 focus:ring-2 focus:ring-indigo-500"></textarea>
        <button className="w-full py-4 bg-indigo-600 text-white font-bold rounded-xl hover:bg-indigo-700">Submit</button>
      </form>
    </div>
  </div>
</div>
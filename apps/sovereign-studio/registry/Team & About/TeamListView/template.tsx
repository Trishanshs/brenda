<div aria-label="TeamListView" className="w-full py-24 bg-white dark:bg-black">
  <div className="max-w-5xl mx-auto px-6 lg:px-8">
    <h2 className="text-3xl font-bold text-gray-900 dark:text-white mb-16 border-b border-gray-200 dark:border-gray-800 pb-4">Our Leadership</h2>
    <div className="space-y-16">
      {[1,2,3].map(i => (
        <div key={i} className="flex flex-row max-md:flex-col gap-8 items-start">
          <img src={`/resources/placeholder-images/avatar-${i}.jpg`} className="w-32 h-32 sm:w-48 sm:h-48 rounded-2xl object-cover grayscale hover:grayscale-0 transition-all" alt="Leader" />
          <div>
            <h3 className="text-2xl font-bold text-gray-900 dark:text-white mb-1">Jane Doe</h3>
            <p className="text-indigo-600 dark:text-indigo-400 font-medium mb-4">Chief Executive Officer</p>
            <p className="text-gray-600 dark:text-gray-400 mb-4 max-w-2xl">Jane brings over 15 years of experience in leading high-growth technology companies. Previously, she was the VP of Product at a major Fortune 500 tech firm, where she led the redesign of their core platform.</p>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>
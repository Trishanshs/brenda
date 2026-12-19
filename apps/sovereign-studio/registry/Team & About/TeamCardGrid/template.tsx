<div aria-label="TeamCardGrid" className="w-full py-24 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-7xl mx-auto px-6 lg:px-8 text-center">
    <h2 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white sm:text-4xl mb-4">Meet the Team</h2>
    <p className="text-lg text-gray-600 dark:text-gray-400 mb-16 max-w-2xl mx-auto">The brilliant minds behind the platform.</p>
    <div className="grid grid-cols-4 max-lg:grid-cols-2 max-md:grid-cols-1 gap-8">
      {[1,2,3,4].map(i => (
        <div key={i} className="bg-white dark:bg-gray-800 rounded-3xl p-6 shadow-sm border border-gray-100 dark:border-gray-700">
          <img src={`/resources/placeholder-images/avatar-${i}.jpg`} className="w-32 h-32 rounded-full mx-auto object-cover mb-6 ring-4 ring-gray-50 dark:ring-gray-900" alt="Team Member" />
          <h3 className="text-lg font-bold text-gray-900 dark:text-white">Member Name</h3>
          <p className="text-indigo-600 dark:text-indigo-400 text-sm font-medium mb-4">Role Title</p>
          <div className="flex justify-center gap-4 text-gray-400">
            <svg className="w-5 h-5 hover:text-gray-900 dark:hover:text-white cursor-pointer transition-colors" fill="currentColor" viewBox="0 0 24 24"><path d="M24 4.557c-.883.392-1.832.656-2.828.775 1.017-.609 1.798-1.574 2.165-2.724-.951.564-2.005.974-3.127 1.195-.897-.957-2.178-1.555-3.594-1.555-3.179 0-5.515 2.966-4.797 6.045-4.091-.205-7.719-2.165-10.148-5.144-1.29 2.213-.669 5.108 1.523 6.574-.806-.026-1.566-.247-2.229-.616-.054 2.281 1.581 4.415 3.949 4.89-.693.188-1.452.232-2.224.084.626 1.956 2.444 3.379 4.6 3.419-2.07 1.623-4.678 2.348-7.29 2.04 2.179 1.397 4.768 2.212 7.548 2.212 9.142 0 14.307-7.721 13.995-14.646.962-.695 1.797-1.562 2.457-2.549z"/></svg>
            <svg className="w-5 h-5 hover:text-gray-900 dark:hover:text-white cursor-pointer transition-colors" fill="currentColor" viewBox="0 0 24 24"><path d="M19 0h-14c-2.761 0-5 2.239-5 5v14c0 2.761 2.239 5 5 5h14c2.762 0 5-2.239 5-5v-14c0-2.761-2.238-5-5-5zm-11 19h-3v-11h3v11zm-1.5-12.268c-.966 0-1.75-.79-1.75-1.764s.784-1.764 1.75-1.764 1.75.79 1.75 1.764-.783 1.764-1.75 1.764zm13.5 12.268h-3v-5.604c0-3.368-4-3.113-4 0v5.604h-3v-11h3v1.765c1.396-2.586 7-2.777 7 2.476v6.759z"/></svg>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>
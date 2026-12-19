<div aria-label="TestimonialsMasonryWall" className="w-full py-24 bg-gray-50 dark:bg-black">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="columns-1 md:columns-2 lg:columns-3 gap-6 space-y-6">
      {[
        { t: "Incredible value for money. Highly recommended!", h: "h-48" },
        { t: "The support team was incredibly helpful when we were migrating our data. The platform itself is rock solid and has saved us hundreds of hours.", h: "h-64" },
        { t: "Beautiful interface and robust API.", h: "h-40" },
        { t: "We were able to launch our MVP in just 2 weeks instead of 2 months. The pre-built components are a game changer for early stage startups.", h: "h-72" },
        { t: "Simplest deployment process I've ever seen.", h: "h-48" },
        { t: "Our developers love it, our designers love it. It's the perfect bridge between the two teams.", h: "h-56" }
      ].map((item, i) => (
        <div key={i} className={`bg-white dark:bg-gray-900 p-8 rounded-2xl shadow-sm border border-gray-200 dark:border-gray-800 break-inside-avoid flex flex-col justify-between ${item.h}`}>
          <p className="text-gray-800 dark:text-gray-200 font-medium">"{item.t}"</p>
          <div className="flex items-center gap-3 mt-4 pt-4 border-t border-gray-100 dark:border-gray-800">
            <div className="w-8 h-8 rounded-full bg-indigo-100 dark:bg-indigo-900 flex items-center justify-center text-indigo-700 dark:text-indigo-300 text-xs font-bold">U{i+1}</div>
            <span className="text-sm font-semibold text-gray-900 dark:text-white">User {i+1}</span>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>
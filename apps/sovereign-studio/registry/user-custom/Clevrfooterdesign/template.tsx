<section>
  <style>
    {`
      @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;500;600;700&display=swap');
    `}
  </style>
  <div className="bg-[#F5F0E8] flex items-center justify-center h-screen w-full">
    <div className="flex flex-col items-center justify-center px-12 py-4 bg-white rounded-lg shadow-md max-w-sm mx-auto text-center">
      <h1 className="text-[72px] font-[900] tracking-[-0.02em]">Do it daily.</h1>
      <div className="flex flex-col items-center justify-center mt-8 w-full px-4 py-6 bg-white rounded-lg shadow-md max-w-sm mx-auto text-center">
        <p className="text-[#C8102E] font-bold text-xl mb-2">Sunshine In Your Inbox</p>
        <p className="text-gray-500 text-sm mb-4">Get 25% off your Starter Kit when you sign up.</p>
        <form action="#" method="POST" className="flex flex-col items-center justify-center w-full px-4 py-6 bg-white rounded-lg shadow-md max-w-sm mx-auto">
          <div className="relative z-0 w-full group mb-4">
            <input
              type="email"
              name="email"
              id="floating_email"
              placeholder="Email"
              required
              className="block px-3 py-2.5 text-gray-900 bg-white border border-gray-300 rounded-lg focus:ring-blue-500 focus:border-blue-500 dark:bg-gray-700 dark:border-gray-600 dark:placeholder-gray-400 dark:text-white dark:focus:ring-blue-500 dark:focus:border-blue-500"
            />
            <label
              htmlFor="floating_email"
              className="absolute text-sm font-normal text-gray-500 left-3 top-2.5 group-focus:left-0 group-focus:text-blue-600 transition duration-150 ease-in-out transform -translate-y-4"
            >
              Email
            </label>
          </div>
          <button type="submit" className="w-full px-4 py-2.5 text-white bg-[#C8102E] border border-transparent rounded-lg focus:ring-blue-500 focus:border-blue-500 font-medium shadow-md hover:bg-blue-700 transition duration-300 ease-in-out">
            Sign Up
          </button>
        </form>
      </div>
      <footer className="flex flex-col items-center justify-center mt-8 w-full px-4 py-6 bg-white rounded-lg shadow-md max-w-sm mx-auto text-center">
        <p className="text-gray-500 text-sm">© 2023 Clevr Brands</p>
        <nav className="mt-2 flex flex-col items-center justify-center space-y-1 w-full px-4 py-6 bg-white rounded-lg shadow-md max-w-sm mx-auto">
          <a href="#" className="text-gray-500 hover:text-blue-500">Privacy Policy</a>
          <a href="#" className="text-gray-500 hover:text-blue-500">Terms of Conditions</a>
          <a href="#" className="text-gray-500 hover:text-blue-500">Site by View Source</a>
        </nav>
      </footer>
    </div>
  </div>
  <footer className="flex flex-col items-center justify-center mt-8 w-full px-4 py-6 bg-white rounded-lg shadow-md max-w-sm mx-auto text-center">
    <p className="text-gray-500 text-sm">Connect</p>
    <nav className="mt-2 flex flex-col items-center justify-center space-y-1 w-full px-4 py-6 bg-white rounded-lg shadow-md max-w-sm mx-auto">
      <a href="#" className="text-gray-500 hover:text-blue-500">Twitter</a>
      <a href="#" className="text-gray-500 hover:text-blue-500">Facebook</a>
      <a href="#" className="text-gray-500 hover:text-blue-500">Instagram</a>
    </nav>
  </footer>
</section>
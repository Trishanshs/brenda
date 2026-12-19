<div className="flex flex-col items-center justify-center h-screen bg-purple-500">
  <div className="w-full max-w-md mx-auto my-24 px-6 py-8 rounded-lg shadow-xl bg-white">
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div className="p-6 text-center md:text-left flex items-center justify-between">
        <div>
          <h3 className="text-2xl font-bold">Let's grow thorough content!</h3>
          <p className="text-sm text-gray-500 mb-2">Shinta helps brands create content that earns attention, builds engagement, and drives real growth.</p>
          <button className="inline-flex items-center px-4 py-2 border border-purple-500 rounded-full bg-white text-purple-500 font-bold hover:bg-purple-500 hover:text-white">Book a call</button>
        </div>
      </div>
      <img src="https://picsum.photos/seed/1/800" alt="Child running in the field with seagulls" className="w-full h-auto object-cover rounded-lg shadow-md"/>
    </div>
  </div>

  <div className="flex flex-col items-center justify-center w-full max-w-md mx-auto my-24 px-6 py-8 rounded-lg shadow-xl bg-pink-50">
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <div className="p-6 text-center md:text-left flex items-center justify-between">
        <h3 className="text-2xl font-bold">UGC that grows your brand.</h3>
        {/* Contact info */}
        <p className="text-sm text-gray-500 mb-2">contact@shinta.com<br/>+12 345 678</p>
      </div>

      {/* Navigation */}
      <nav className="flex flex-col items-center justify-center">
        <a href="#" className="block py-2 px-4 rounded-full bg-gray-100 text-purple-500 font-bold hover:bg-purple-500 hover:text-white">Home</a>
        <a href="#" className="block py-2 px-4 rounded-full bg-gray-100 text-purple-500 font-bold hover:bg-purple-500 hover:text-white">Projects</a>
        <a href="#" className="block py-2 px-4 rounded-full bg-gray-100 text-purple-500 font-bold hover:bg-purple-500 hover:text-white">Blog</a>
        <a href="#" className="block py-2 px-4 rounded-full bg-gray-100 text-purple-500 font-bold hover:bg-purple-500 hover:text-white">About</a>
      </nav>

      {/* Legal */}
      <div className="flex flex-col items-center justify-center">
        <p className="text-sm text-gray-500 mb-2">Privacy Policy</p>
        <p className="text-sm text-gray-500 mb-2">Terms & Condition</p>
      </div>

      {/* Newsletter */}
      <form className="w-full max-w-md mx-auto my-4 px-6 py-8 rounded-lg shadow-xl bg-white">
        <h3 className="text-2xl font-bold">Newsletter</h3>
        <p className="text-sm text-gray-500 mb-2">Sign up for our newsletter to stay up to date with the latest motion design & studio news.</p>
        <input type="email" placeholder="Email Address" className="w-full px-4 py-2 border rounded-lg shadow-md"/>
        <button className="inline-flex items-center px-4 py-2 mt-2 border border-purple-500 rounded-full bg-white text-purple-500 font-bold hover:bg-purple-500 hover:text-white">Submit</button>
      </form>

    </div>
  </div>

  {/* Footer */}
  <footer className="flex flex-col items-center justify-center w-full max-w-md mx-auto my-24 px-6 py-8 rounded-lg shadow-xl bg-pink-50">
    <img src="https://picsum.photos/seed/1/300" alt="Shinta logo" className="w-32 h-32 object-cover rounded-full shadow-md"/>
    <p className="text-sm text-gray-500 mb-2">© 2026 SHINTA. ALL RIGHTS RESERVED.</p>
    <div className="flex items-center justify-center">
      {/* Social media */}
      <a href="#" className="block py-2 px-4 rounded-full bg-gray-100 text-purple-500 font-bold hover:bg-purple-500 hover:text-white">Follow us</a>
      <img src="https://via.placeholder.com/30" alt="Facebook icon" className="w-6 h-6"/>
      <img src="https://via.placeholder.com/30" alt="Twitter icon" className="w-6 h-6 ml-2"/>
      <img src="https://via.placeholder.com/30" alt="Instagram icon" className="w-6 h-6 ml-2"/>
    </div>
  </footer>

</div>
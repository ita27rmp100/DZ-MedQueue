import { BrowserRouter } from 'react-router-dom';
import { I18nProvider } from './context/I18nProvider.jsx';
import { ToastProvider } from './context/ToastProvider.jsx';
import { AppRoutes } from './routes/AppRoutes.jsx';

export default function App() {
  return (
    <I18nProvider>
      <ToastProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ToastProvider>
    </I18nProvider>
  );
}

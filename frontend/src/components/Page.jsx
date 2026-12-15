// <Page title="My reservations" actions={<Button>New</Button>}> ... </Page>
export default function Page({ title, actions = null, children }) {
  return (
    <div className="page">
      {(title || actions) && (
        <div className="page-head">
          {title && <h1>{title}</h1>}
          {actions && <div className="page-actions">{actions}</div>}
        </div>
      )}
      {children}
    </div>
  );
}
